"""Layer C loop: advance every eligible task until nothing can move without a person."""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from . import adapters as adapter_mod
from . import context
from .util import (EXIT_BLOCKED, EXIT_INTERRUPTED, EXIT_OK, HarnessError, Refused, identity_alive, iso, later, now,
                   process_start)

SELF = ("orchestrator",)


class Scheduler:
    def __init__(self, harness, adapters=None, log=print):
        self.h = harness
        self.adapters = adapters if adapters is not None else adapter_mod.load(harness.project)
        self.log = log
        self.sessions = {}  # task_id -> (adapter, session_id)

    def run(self, max_cycles=500, dry_run=False, max_seconds=None):
        """Advance until done, paused, or blocked on a person.

        `max_cycles` limits livelock only: consecutive cycles that emit events without changing any task, claim
        or run state. Waiting on live automated workers is not counted (QA03-F01); it is bounded by each
        adapter's `timeout_seconds` and, if given, by `max_seconds`, which is reported as an explicit budget stop
        that leaves claims in place for `harness resume`."""
        h = self.h
        h.require_trust()
        if dry_run:
            return self.preview()
        h.sync()
        with h.store.tx():
            owner = h.store.get_meta("scheduler_pid")
            if isinstance(owner, int):
                owner = {"pid": owner}
            if owner and owner.get("pid") != os.getpid() and identity_alive(owner.get("pid"), owner.get("start")):
                raise Refused(f"another scheduler is already running (pid {owner['pid']})")
            h.store.set_meta("scheduler_pid", {"pid": os.getpid(), "start": process_start(os.getpid())})
        h.store.set_meta("cancel_requested", False)
        h.store.set_meta("scheduler_budget", None)
        started = time.monotonic()
        idle_churn = 0
        try:
            while True:
                if h.store.get_meta("cancel_requested"):  # QA03-F03: before the paused exit
                    self.cancel_all()
                if h.store.get_meta("paused"):
                    break
                before, state = self._last_event(), self._state_signature()
                self.cycle()
                if self._last_event() != before:
                    idle_churn = 0 if self._state_signature() != state else idle_churn + 1
                    if idle_churn >= max_cycles:
                        self._budget("livelock", f"{max_cycles} consecutive cycles changed no task, claim or run")
                        break
                    continue
                if not self._sessions_running():
                    break
                if max_seconds is not None and time.monotonic() - started > max_seconds:
                    self._budget("wall-time", f"max_seconds={max_seconds} reached while "
                                              f"{len(self.sessions)} worker(s) still run")
                    break
                time.sleep(0.5)  # local process check only; no model is polled
        except KeyboardInterrupt:
            h.store.event("scheduler_interrupted")
            raise
        finally:
            h.store.set_meta("scheduler_pid", None)
        h.store.event("scheduler_stopped", seconds=round(time.monotonic() - started, 1))
        return self.summary()

    def cycle(self):
        h = self.h
        self.collect()  # before reconcile: a finished worker's handoff must win over its dead pid
        h.reconcile(tracked=set(self.sessions))
        h.open_human_tasks()
        with ThreadPoolExecutor(max_workers=max(1, h.project.limits["max_commands"])) as pool:
            jobs = [pool.submit(self._safely, fn, tid) for fn, tid in self._deterministic()]
            for job in jobs:
                job.result()
        h.promote()
        self.dispatch()

    def _safely(self, fn, tid):
        try:
            fn(tid)
        except Refused as e:  # lock or overlap: stays eligible and is retried next cycle
            if self.h.store.get_meta(f"deferred:{tid}") != str(e):
                self.h.store.set_meta(f"deferred:{tid}", str(e))
                self.log(f"  {tid} deferred: {e}")
        finally:
            self.h.store.close()

    def _deterministic(self):
        work = []
        for tid, spec, row in self._rows():
            if row["state"] == "READY" and spec["type"] == "SCRIPT":
                work.append((self.h.execute_script, tid))
            elif row["state"] == "AWAITING_VERIFICATION" and not self.h.live_claim(tid) \
                    and not (spec["review"] and row["checks_passed"]):
                work.append((self.h.verify, tid))
        return work

    def _rows(self):
        rows = {r["id"]: r for r in self.h.store.all("SELECT * FROM tasks")}
        return [(tid, spec, rows[tid]) for tid, spec in self.h.project.tasks.items() if tid in rows]

    def collect(self):
        """Publish finished handoffs; classify sessions that ended without one."""
        h = self.h
        for claim in h.store.all("SELECT * FROM claims WHERE status IN ('active','stale') "
                                 "AND role<>'orchestrator'"):
            tid = claim["task_id"]
            adapter, session = self.sessions.get(tid, (self.adapters.get(claim["adapter"]), None))
            if adapter is None:
                continue
            if session and adapter.status(session) == "running":
                age = (now() - datetime.fromisoformat(claim["claimed_at"])).total_seconds()
                if h.store.get_meta("cancel_requested") or age > adapter.config.get("timeout_seconds", 3600):
                    adapter.cancel(session)
                    self.log(f"  {tid} agent session stopped (timeout or cancellation)")
                else:
                    h.renew(tid, claim["agent_id"])  # alive and observed, so the lease is current
                continue
            adapter.retrieve_handoff(h, claim)
            result = h.publish_inbox(tid)
            if result:
                self.log(f"  {tid} handoff {result}")
                if result == "accepted":
                    self.sessions.pop(tid, None)
                    continue
            if not session:
                continue  # manual assignment still open
            self.sessions.pop(tid)
            if not h.live_claim(tid):
                continue
            kind = adapter.classify_error(session)
            if kind == "usage_limit":
                self.mark_down(adapter, "usage limit")
                h.interrupt(tid, f"{adapter.name}: usage limit reached", True)
                h.recover(tid)
                self.log(f"  {tid} interrupted by usage limit; assignment and worktree preserved")
            else:
                reason = f"{adapter.name} ended without an accepted handoff" + (f" ({result})" if result else "")
                h.fail(tid, claim["agent_id"], reason)
                self.log(f"  {tid} {reason}")
        # A handoff dropped straight into the inbox by a person.
        for path in (h.project.dir / "inbox").glob("*.json"):
            self.log(f"  {path.stem} handoff {h.publish_inbox(path.stem)}")

    def _state_signature(self):
        h = self.h
        return (tuple(tuple(r) for r in h.store.all("SELECT id,state,generation,head_sha,checks_passed FROM tasks "
                                                    "ORDER BY id")),
                tuple(tuple(r) for r in h.store.all("SELECT id,status FROM claims ORDER BY id")),
                h.store.one("SELECT COUNT(*) n FROM runs")["n"], h.store.one("SELECT COUNT(*) n FROM handoffs")["n"])

    def _budget(self, kind, detail):
        """An intentional stop with live work: say so, keep claims, and tell the owner how to continue."""
        running = sorted(self.sessions)
        self.h.store.set_meta("scheduler_budget", {"kind": kind, "detail": detail, "running": running})
        self.h.store.event("scheduler_budget_reached", budget=kind, detail=detail, running=running)
        self.log(f"  scheduler stopped: {detail}; claims kept. `harness resume` collects their handoffs.")

    def cancel_all(self):
        """Owner cancellation: stop and reap every automated worker this scheduler started. A worker whose
        termination cannot be confirmed keeps its claim (stale) so nothing is reassigned over it."""
        h = self.h
        for tid, (adapter, session) in list(self.sessions.items()):
            claim = h.live_claim(tid)
            adapter.cancel(session)
            stopped = adapter.wait_stopped(session, timeout=15)
            self.sessions.pop(tid, None)
            if not claim:
                continue
            if stopped:
                h.interrupt(tid, "cancelled by the owner (worker stopped)", True)
                h.recover(tid)
                h.store.event("worker_cancelled", task_id=tid, adapter=adapter.name)
                self.log(f"  {tid} worker stopped by cancellation; worktree preserved")
            else:
                h.interrupt(tid, "cancellation requested but the worker could not be confirmed stopped", False)
                h.store.event("cancel_unconfirmed", task_id=tid, adapter=adapter.name)
                self.log(f"  {tid} could not confirm the worker stopped; claim kept as stale")
        h.store.set_meta("cancel_requested", False)

    def mark_down(self, adapter, reason):
        seconds = adapter.config.get("cooldown_seconds", 3600)
        self.h.store.set_meta(f"adapter_down:{adapter.name}", {"until": later(seconds), "reason": reason})
        self.h.store.event("adapter_unavailable", task_id=None, adapter=adapter.name, reason=reason)

    def usable(self, spec):
        names = self.h.project.config.get("routing", {}).get(spec["complexity"]) or list(self.adapters)
        out = []
        # Automated adapters first; manual is the fallback.
        for name in sorted(names, key=lambda n: getattr(self.adapters.get(n), "level", "") != "automated"):
            a = self.adapters.get(name)
            down = self.h.store.get_meta(f"adapter_down:{name}")
            if a and a.supports(spec) and a.available() and not (down and down["until"] > iso()):
                out.append(a)
        return out

    def dispatch(self):
        h = self.h
        limits = h.project.limits
        queue = []
        for tid, spec, row in self._rows():
            if row["state"] == "AWAITING_VERIFICATION" and spec["review"] and not h.live_claim(tid) \
                    and row["checks_passed"]:
                queue.append((0, tid, spec, row))
            elif row["state"] == "READY" and spec["type"] in ("AGENT", "HYBRID", "REVIEW"):
                queue.append((1, tid, spec, row))
        for _, tid, spec, row in sorted(queue, key=lambda q: q[0]):
            live = h.store.one("SELECT COUNT(*) n FROM claims WHERE status IN ('active','stale') "
                               "AND role<>'orchestrator'")["n"]
            used = h.store.one("SELECT COUNT(*) n FROM claims WHERE role<>'orchestrator'")["n"]
            if live >= limits["max_agents"]:
                break
            if used >= limits["max_assignments"]:
                if not h.store.get_meta("budget_reached"):
                    h.store.set_meta("budget_reached", True)
                    h.store.event("budget_reached", max_assignments=limits["max_assignments"])
                break
            options = self.usable(spec)
            if not options:
                continue
            adapter = options[0]
            agent = f"{adapter.name}-{used + 1}"
            try:
                claim = h.claim(tid, agent, adapter=adapter.name, capabilities=spec["capabilities"])
            except Refused as e:
                h.store.set_meta(f"deferred:{tid}", str(e))
                continue
            packet = context.build(h, tid)
            try:
                session = adapter.submit(h, claim, packet)
            except (OSError, HarnessError) as e:
                self.mark_down(adapter, str(e))
                h.release(tid, agent, f"could not start {adapter.name}: {e}")
                continue
            h.renew(tid, agent, pid=session["pid"])
            if adapter.level == "automated":
                self.sessions[tid] = (adapter, session["session_id"])
                self.log(f"  {tid} -> {agent}")
            else:
                self.log(f"  {tid} needs an agent session: give it {packet}")

    def _sessions_running(self):
        return any(a.status(s) in ("running", "exited") for a, s in self.sessions.values())

    def _last_event(self):
        return self.h.store.one("SELECT COALESCE(MAX(seq),0) n FROM events")["n"]

    def preview(self):
        from . import graph
        states = self.h.states()
        lines = []
        for tid, spec in self.h.project.tasks.items():
            state = states.get(tid, "PLANNED")
            waiting = [d for d, _, _ in graph.unmet(self.h.project, states, tid)]
            if state not in ("COMPLETED", "CANCELLED"):
                lines.append({"task": tid, "type": spec["type"], "state": state, "waiting_on": waiting,
                              "commands": [self.h.project.commands[c]["argv"] for c in spec["verify"]]})
        return {"outcome": "dry-run", "exit_code": EXIT_OK, "tasks": lines}

    def summary(self):
        h = self.h
        states = h.states()
        live = [s for t, s in states.items() if t in h.project.tasks and s != "CANCELLED"]
        budget = h.store.get_meta("scheduler_budget")
        if h.store.get_meta("paused"):
            outcome, code = "paused", EXIT_INTERRUPTED
        elif budget:
            outcome, code = "budget", EXIT_BLOCKED
        elif live and all(s == "COMPLETED" for s in live):
            outcome, code = "complete", EXIT_OK
        else:
            outcome, code = "blocked", EXIT_BLOCKED
        waiting = []
        for tid, spec, row in self._rows():
            state = row["state"]
            if state in ("COMPLETED", "CANCELLED", "PLANNED"):
                continue
            why = row["note"].splitlines()[0][:200] if row["note"] else ""
            if state == "AWAITING_APPROVAL":
                why = why or "owner approval (`harness approvals list`)"
            elif h.live_claim(tid):
                claim = h.live_claim(tid)
                why = f"assigned to {claim['agent_id']} ({claim['status']})"
            elif state == "READY" or (state == "AWAITING_VERIFICATION" and spec["review"]):
                why = h.store.get_meta(f"deferred:{tid}") or \
                    ("assignment budget reached" if h.store.get_meta("budget_reached") else
                     "no available agent adapter")
            waiting.append({"task": tid, "state": state, "why": why})
        done = sum(s == "COMPLETED" for s in live)
        out = {"outcome": outcome, "exit_code": code, "completed": done, "total": len(live), "waiting": waiting}
        if budget:
            out["budget"] = budget
        return out


def dumps(summary):
    return json.dumps(summary, indent=2)
