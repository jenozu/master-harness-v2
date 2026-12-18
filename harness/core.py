"""The orchestration engine: trust, plan sync, claims, leases, locks, handoffs, verification, approvals.

Every check-then-write happens inside one BEGIN IMMEDIATE transaction.
"""
import json
import os
import uuid
from fnmatch import fnmatchcase
from pathlib import Path

from . import ci, gitops, graph
from .config import ID_RE, Project
from .db import Store
from .executor import Executor, aggregate, reconcile_runs
from .state import move
from .util import (HarnessError, Refused, canonical, globs_overlap, iso, later, now, path_match, pid_alive,
                   sha, write_json)

HANDOFF_REQUIRED = ("schema_version", "project_id", "task_id", "agent_id", "assignment_generation", "status",
                    "repository", "branch", "base_sha", "head_sha", "changed_files", "blockers",
                    "requires_human")


class Harness:
    def __init__(self, root):
        self.project = Project(root)
        self.store = Store(self.project.dir / "state.db")
        self.executor = Executor(self.project, self.store)

    def close(self):
        self.store.close()

    # ---------- trust and plan ----------

    def trusted(self):
        return self.store.get_meta("trust_hash") == self.project.trust_hash()

    def require_trust(self):
        self.project.load()
        if not self.trusted():
            raise Refused("project.json, commands.json or plan.json changed since the owner trusted them "
                          "(or were never trusted). Review them, then run `harness trust`.")

    def trust(self, approver):
        """Owner only: authorise the current configuration, command manifest and plan."""
        self._refuse_agent("trust the project configuration")
        self.project.load()
        digest = self.project.trust_hash()
        self.store.set_meta("trust_hash", digest)
        self.store.event("trusted", approver, digest=digest)
        self.sync()

    @staticmethod
    def _refuse_agent(what):
        if os.environ.get("HARNESS_AGENT_ID"):
            raise Refused(f"an agent session may not {what}")

    def sync(self):
        """Load the trusted plan into state. Changed or removed tasks lose earlier results."""
        self.require_trust()
        with self.store.tx() as c:
            known = {r["id"]: dict(r) for r in c.execute("SELECT * FROM tasks").fetchall()}
            for tid, spec in self.project.tasks.items():
                digest = sha(spec)
                row = known.get(tid)
                if row is None:
                    c.execute("INSERT INTO tasks(id,phase,spec,spec_hash,state,updated) VALUES(?,?,?,?,?,?)",
                              (tid, spec["phase"], canonical(spec), digest, "PLANNED", iso()))
                elif row["spec_hash"] != digest and not self.live_claim(tid):
                    c.execute("UPDATE tasks SET phase=?,spec=?,spec_hash=? WHERE id=?",
                              (spec["phase"], canonical(spec), digest, tid))
                    if row["state"] not in ("PLANNED", "READY"):
                        move(self.store, tid, "PLANNED", note="plan changed; earlier results invalidated",
                             attempts=0, checks_passed=0)
            for tid, row in known.items():
                if tid not in self.project.tasks and row["state"] not in ("CANCELLED", "COMPLETED") \
                        and not self.live_claim(tid):
                    move(self.store, tid, "CANCELLED", note="removed from plan")
        self.promote()

    def task(self, tid):
        row = self.store.one("SELECT * FROM tasks WHERE id=?", tid)
        if row is None:
            raise Refused(f"unknown task {tid}")
        row["spec"] = json.loads(row["spec"])
        return row

    def states(self):
        return {r["id"]: r["state"] for r in self.store.all("SELECT id,state FROM tasks")}

    def promote(self):
        """PLANNED -> READY when prerequisites are satisfied (and back if they are invalidated)."""
        with self.store.tx():
            states = self.states()
            for tid, state in states.items():
                if tid not in self.project.tasks or state not in ("PLANNED", "READY"):
                    continue
                waiting = graph.unmet(self.project, states, tid)
                if state == "PLANNED" and not waiting:
                    move(self.store, tid, "READY")
                elif state == "READY" and waiting:
                    move(self.store, tid, "PLANNED", note="prerequisite no longer satisfied")

    # ---------- claims and locks ----------

    def live_claim(self, tid):
        return self.store.one("SELECT * FROM claims WHERE task_id=? AND status IN ('active','stale')", tid)

    def _wanted_locks(self, spec, role):
        if role == "reviewer" or spec["type"] == "REVIEW":
            return []
        locks = [(spec["repository"], "files", g) for g in spec["files"]]
        locks += [("*", "resource", r) for r in spec["resources"]]
        for name, patterns in self.project.shared_resources.items():
            if any(globs_overlap(p, f) for p in patterns for f in spec["files"]):
                locks.append((spec["repository"], "resource", name))
        for cid in spec["verify"] if spec["type"] == "SCRIPT" else []:
            locks += [("*", "resource", r) for r in self.project.commands[cid]["resources"]]
        return locks

    def lock_conflict(self, spec, role="agent"):
        held = self.store.all("SELECT l.*, c.task_id FROM locks l JOIN claims c ON c.id=l.claim_id "
                              "WHERE c.status IN ('active','stale')")
        for repo, kind, name in self._wanted_locks(spec, role):
            for h in held:
                if h["kind"] != kind or (repo != h["repository"] and "*" not in (repo, h["repository"])):
                    continue
                if h["name"] == name or (kind == "files" and globs_overlap(name, h["name"])):
                    return f"{kind} '{name}' is held by task {h['task_id']}"
        return None

    def predecessors(self, tid):
        """Earlier candidates this task must build on: prerequisites plus finished tasks sharing files."""
        spec = self.project.tasks[tid]
        wanted = set(graph.ancestors(self.project, tid))
        rows = self.store.all("SELECT id,head_sha,state,updated FROM tasks WHERE head_sha IS NOT NULL "
                              "ORDER BY updated")
        out = []
        for r in rows:
            other = self.project.tasks.get(r["id"])
            if other is None or r["id"] == tid or graph.LEVEL.get(r["state"], 0) < 1:
                continue
            overlap = graph.scopes_overlap(spec, other) and graph.LEVEL[r["state"]] >= 2
            if r["id"] in wanted or overlap:
                out.append((r["id"], other["repository"], r["head_sha"]))
        return out

    def claim(self, tid, agent_id, role=None, session_id=None, adapter="manual", lease=None, capabilities=None):
        """Atomically give one agent one task, its locks and an isolated worktree."""
        self.require_trust()
        if not ID_RE.fullmatch(agent_id):
            raise Refused("agent id may contain only letters, digits, . _ -")
        lease = lease or self.project.limits["lease_seconds"]
        with self.store.tx() as c:
            task = self.task(tid)
            spec, state = task["spec"], task["state"]
            if self.live_claim(tid):
                raise Refused(f"task {tid} is already claimed")
            if state == "AWAITING_VERIFICATION" and spec["review"]:
                role = "reviewer"
                if not task["checks_passed"] and spec["verify"]:
                    raise Refused(f"task {tid}: deterministic checks have not passed yet")
                if agent_id == task["author"]:
                    raise Refused(f"task {tid}: independent review cannot be done by its author")
            elif state == "READY" and spec["type"] != "HUMAN":
                role = role or ("orchestrator" if spec["type"] == "SCRIPT" else "agent")
                if spec["type"] == "SCRIPT" and role != "orchestrator":
                    raise Refused(f"task {tid} is a SCRIPT task; `harness start` runs it without AI")
                if spec["type"] == "REVIEW":
                    authors = {self.task(d)["author"] for d in graph.edges(self.project, tid)}
                    if agent_id in authors:
                        raise Refused(f"task {tid}: a reviewer may not review their own work")
            else:
                raise Refused(f"task {tid} is {state}, not claimable")
            missing = set(spec["capabilities"]) - set(capabilities or spec["capabilities"])
            if missing:
                raise Refused(f"agent {agent_id} lacks capabilities {sorted(missing)}")
            conflict = self.lock_conflict(spec, role)
            if conflict:
                raise Refused(f"task {tid} cannot start: {conflict}")
            if role != "reviewer" and state == "READY":
                for other, t in self.project.tasks.items():
                    s = self.states().get(other)
                    if other != tid and graph.scopes_overlap(spec, t) and s in (
                            "IMPLEMENTED", "AWAITING_VERIFICATION", "VERIFYING", "FAILED", "INTERRUPTED"):
                        raise Refused(f"task {tid} overlaps unfinished candidate {other} ({s}); serialised")
            generation = task["generation"] + 1
            branch = task["branch"] or f"harness/{self.project.id}/{tid}"
            worktree = task["worktree"] or str(self.project.root.parent /
                                                f"{self.project.root.name}.worktrees" / self.project.id / tid)
            claim_id = c.execute(
                "INSERT INTO claims(task_id,agent_id,session_id,generation,role,status,claimed_at,expires_at,"
                "heartbeat_at,repository,branch,worktree,base_sha,pid,adapter) "
                "VALUES(?,?,?,?,?,'active',?,?,?,?,?,?,?,?,?)",
                (tid, agent_id, session_id or uuid.uuid4().hex, generation, role, iso(), later(lease), iso(),
                 spec["repository"], branch, worktree, task["base_sha"],
                 os.getpid() if role == "orchestrator" else None, adapter)).lastrowid
            for lock in self._wanted_locks(spec, role):
                c.execute("INSERT INTO locks VALUES(?,?,?,?)", (claim_id, *lock))
            if role == "reviewer":
                move(self.store, tid, "VERIFYING", agent_id, "reviewer", generation=generation)
            else:
                move(self.store, tid, "CLAIMED", agent_id, "agent" if role == "agent" else "orchestrator",
                     generation=generation)
            self.store.event("claim", agent_id, tid, generation=generation, role=role)
        try:
            self._prepare_worktree(tid, claim_id)
        except HarnessError as e:
            self._end_claim(claim_id, "failed")
            move(self.store, tid, "BLOCKED", note=str(e))
            raise Refused(f"task {tid} blocked: {e}")
        return self.store.one("SELECT * FROM claims WHERE id=?", claim_id)

    def _prepare_worktree(self, tid, claim_id):
        claim = self.store.one("SELECT * FROM claims WHERE id=?", claim_id)
        task = self.task(tid)
        spec = task["spec"]
        repo = self.project.repo_path(spec["repository"])
        baseline = gitops.rev(repo, self.project.repos[spec["repository"]]["baseline"])
        path = gitops.ensure_worktree(repo, claim["worktree"], claim["branch"], task["base_sha"] or baseline)
        base = task["base_sha"]
        if claim["role"] != "reviewer":
            fresh = gitops.rev(path) if base is None else None
            for dep, dep_repo, head in self.predecessors(tid):
                if dep_repo != spec["repository"]:
                    continue
                conflicts = gitops.merge_into(path, head) if not gitops.dirty_files(path) else []
                if conflicts:
                    raise HarnessError(f"merge conflict with {dep}: {', '.join(conflicts)}. "
                                       "Add an integration task to reconcile them.")
                fresh = gitops.rev(path) if base is None else None
            base = base or fresh
        with self.store.tx() as c:
            c.execute("UPDATE claims SET base_sha=? WHERE id=?", (base, claim_id))
            c.execute("UPDATE tasks SET branch=?,worktree=?,base_sha=? WHERE id=?",
                      (claim["branch"], claim["worktree"], base, tid))

    def _claim_for(self, tid, agent_id, generation=None):
        claim = self.live_claim(tid)
        if not claim or claim["agent_id"] != agent_id or (generation and claim["generation"] != generation):
            raise Refused(f"agent {agent_id} does not hold the current assignment of task {tid} "
                          "(stale or released)")
        return claim

    def _end_claim(self, claim_id, status):
        with self.store.tx() as c:
            c.execute("UPDATE claims SET status=? WHERE id=?", (status, claim_id))

    def renew(self, tid, agent_id, lease=None, pid=None):
        with self.store.tx() as c:
            claim = self._claim_for(tid, agent_id)
            c.execute("UPDATE claims SET status='active',heartbeat_at=?,expires_at=?,pid=COALESCE(?,pid) "
                      "WHERE id=?", (iso(), later(lease or self.project.limits["lease_seconds"]), pid,
                                     claim["id"]))
            if claim["role"] == "agent" and self.task(tid)["state"] == "CLAIMED":
                move(self.store, tid, "RUNNING", agent_id, "agent")

    def release(self, tid, agent_id, note="released"):
        """Give the task back. The worktree and any uncommitted work stay where they are."""
        with self.store.tx():
            claim = self._claim_for(tid, agent_id)
            self._end_claim(claim["id"], "released")
            if claim["role"] == "reviewer":
                move(self.store, tid, "AWAITING_VERIFICATION", note=note) \
                    if self.task(tid)["state"] == "VERIFYING" else None
            else:
                move(self.store, tid, "READY", agent_id, "agent", note=note)

    def fail(self, tid, agent_id, reason):
        with self.store.tx():
            claim = self._claim_for(tid, agent_id)
            self._end_claim(claim["id"], "failed")
            self._record_failure(tid, reason)

    def _record_failure(self, tid, reason):
        task = self.task(tid)
        attempts = task["attempts"] + 1
        move(self.store, tid, "FAILED", note=reason[:4000], attempts=attempts, checks_passed=0)
        if attempts < task["spec"]["max_attempts"]:
            move(self.store, tid, "READY", note=reason[:4000])
        else:
            move(self.store, tid, "BLOCKED", note=f"retry limit ({attempts}) reached: {reason[:3800]}")

    def interrupt(self, tid, reason, worker_stopped):
        """The worker stopped (usage limit, crash). With proof it is gone the task becomes reassignable;
        otherwise the claim is held as stale until someone confirms."""
        with self.store.tx() as c:
            claim = self.live_claim(tid)
            if not claim:
                raise Refused(f"task {tid} has no live claim")
            if not worker_stopped:
                c.execute("UPDATE claims SET status='stale' WHERE id=?", (claim["id"],))
                self.store.event("claim_stale", task_id=tid, reason=reason)
                return
            self._end_claim(claim["id"], "interrupted")
            state = self.task(tid)["state"]
            if claim["role"] == "reviewer":
                if state == "VERIFYING":
                    move(self.store, tid, "AWAITING_VERIFICATION", note=reason)
            else:
                move(self.store, tid, "INTERRUPTED", note=reason)

    def recover(self, tid, confirm_stopped=False):
        """Make an interrupted or stale assignment eligible again, preserving its worktree."""
        claim = self.live_claim(tid)
        if claim:
            expired = claim["status"] == "stale" or claim["expires_at"] < iso()
            dead = claim["pid"] and not pid_alive(claim["pid"])
            if not (dead or confirm_stopped):
                raise Refused(f"task {tid}: the worker ({claim['agent_id']}) may still be running. Stop it, "
                              "then rerun with --confirm-stopped." if expired else
                              f"task {tid}: the claim is still current")
            self.interrupt(tid, "recovered", True)
        task = self.task(tid)
        preserved = []
        if task["worktree"] and Path(task["worktree"]).is_dir():
            preserved = gitops.dirty_files(task["worktree"])
        if task["state"] in ("INTERRUPTED", "BLOCKED"):
            move(self.store, tid, "READY", note=f"{task['note']} (recovered; worktree and uncommitted work preserved)")
        self.store.event("recovered", task_id=tid, uncommitted=preserved)
        return preserved

    def reconcile(self, tracked=()):
        """Deterministic restart recovery. Never re-runs or re-assigns finished work.

        `tracked`: tasks whose agent process the caller is observing and will classify itself.
        """
        summary = {"interrupted_runs": reconcile_runs(self.store), "stale_claims": [], "recovered": []}
        for claim in self.store.all("SELECT * FROM claims WHERE status IN ('active','stale')"):
            tid = claim["task_id"]
            if tid in tracked:
                continue
            if claim["role"] == "orchestrator" and claim["pid"] and not pid_alive(claim["pid"]):
                self._end_claim(claim["id"], "interrupted")
                move(self.store, tid, "INTERRUPTED", note="scheduler stopped during execution")
                move(self.store, tid, "READY", note="will re-run")
                summary["recovered"].append(tid)
            elif claim["pid"] and not pid_alive(claim["pid"]) and claim["role"] != "orchestrator":
                self.interrupt(tid, "worker process ended without a handoff", True)
                if self.task(tid)["state"] == "INTERRUPTED":
                    move(self.store, tid, "READY", note="worker exited; worktree preserved")
                summary["recovered"].append(tid)
            elif claim["status"] == "active" and claim["expires_at"] < iso():
                self.interrupt(tid, "lease expired", False)
                summary["stale_claims"].append(tid)
            elif claim["status"] == "stale":
                summary["stale_claims"].append(tid)
        # Work interrupted between two transactions of the verification pipeline.
        for r in self.store.all("SELECT id FROM tasks WHERE state='IMPLEMENTED'"):
            move(self.store, r["id"], "AWAITING_VERIFICATION", note="resumed")
        for r in self.store.all("SELECT id FROM tasks WHERE state='VERIFYING'"):
            if not self.live_claim(r["id"]) and not self._verifier_alive(r["id"]):
                move(self.store, r["id"], "AWAITING_VERIFICATION", note="verification interrupted; will re-run")
        for r in self.store.all("SELECT id FROM tasks WHERE state='VERIFIED'"):
            self.accept(r["id"])
        for r in self.store.all("SELECT id FROM tasks WHERE state='ACCEPTED'"):
            move(self.store, r["id"], "COMPLETED")
        self.promote()
        return summary

    def _verifier_alive(self, tid):
        pid = self.store.get_meta(f"verifier:{tid}")
        return bool(pid) and pid != os.getpid() and pid_alive(pid)

    # ---------- handoffs ----------

    def template(self, tid):
        claim, task = self.live_claim(tid), self.task(tid)
        if not claim:
            raise Refused(f"task {tid} has no live claim")
        head = gitops.rev(claim["worktree"])
        body = {"schema_version": 1, "project_id": self.project.id, "task_id": tid, "phase_id": task["phase"],
                "agent_id": claim["agent_id"], "assignment_generation": claim["generation"],
                "status": "awaiting_verification", "repository": claim["repository"], "branch": claim["branch"],
                "worktree": claim["worktree"], "base_sha": claim["base_sha"], "head_sha": head,
                "changed_files": gitops.changed_files(claim["worktree"], claim["base_sha"], head)
                if claim["base_sha"] else [], "contracts_changed": [], "tests_executed": [], "evidence_ids": [],
                "known_limitations": [], "unresolved_defects": [], "dependencies": [], "blockers": [],
                "recommended_next_tasks": [], "required_human_decisions": [], "requires_human": False,
                "recovery_instructions": ""}
        if claim["role"] == "reviewer" or task["spec"]["type"] == "REVIEW":
            body.update(status="review_complete", verdict="approve|reject", findings=[])
        return body

    def submit(self, body):
        """Validate a handoff against claim, git and scope. Rejections are recorded and change nothing."""
        if not isinstance(body, dict):
            raise Refused("handoff must be a JSON object")
        tid, agent = str(body.get("task_id", "")), str(body.get("agent_id", ""))
        try:
            claim = self._validate(body)
        except Refused as e:
            with self.store.tx() as c:
                c.execute("INSERT INTO handoffs(task_id,generation,agent_id,accepted,reason,body,created) "
                          "VALUES(?,?,?,0,?,?,?)", (tid, _int(body.get("assignment_generation")), agent, str(e),
                                                    canonical(body), iso()))
                self.store.event("handoff_rejected", agent or "unknown", tid, reason=str(e))
            raise
        with self.store.tx() as c:
            claim = self._claim_for(tid, agent, body["assignment_generation"])  # re-check under the lock
            c.execute("INSERT INTO handoffs(task_id,generation,agent_id,accepted,reason,body,created) "
                      "VALUES(?,?,?,1,'',?,?)", (tid, claim["generation"], agent, canonical(body), iso()))
            self._end_claim(claim["id"], "completed")
            self.store.event("handoff_accepted", agent, tid, head=body["head_sha"])
            task = self.task(tid)
            if claim["role"] == "reviewer":
                if body["verdict"] == "approve":
                    move(self.store, tid, "VERIFIED", note=f"reviewed by {agent}")
                else:
                    self._record_failure(tid, "review rejected: " + "; ".join(map(str, body.get("findings", []))))
            else:
                if task["state"] == "CLAIMED":
                    move(self.store, tid, "RUNNING", agent, "agent")
                if body["status"] == "blocked":
                    move(self.store, tid, "BLOCKED", note="; ".join(map(str, body["blockers"])) or "blocked")
                elif task["spec"]["type"] == "REVIEW" and body.get("verdict") != "approve":
                    move(self.store, tid, "BLOCKED", note="review found problems: " +
                         "; ".join(map(str, body.get("findings", []))))
                else:
                    move(self.store, tid, "IMPLEMENTED", head_sha=body["head_sha"], author=agent)
                    move(self.store, tid, "AWAITING_VERIFICATION")
            if body.get("requires_human"):
                self.request_approval(tid, "decision", "; ".join(map(str, body.get("required_human_decisions", [])))
                                      or "agent asked for a human decision")
        self._after_verified(tid)
        return self.task(tid)

    def _validate(self, body):
        missing = [k for k in HANDOFF_REQUIRED if k not in body]
        if missing:
            raise Refused(f"handoff lacks required field(s): {', '.join(missing)}")
        if body["schema_version"] != 1:
            raise Refused("unsupported handoff schema_version")
        if body["project_id"] != self.project.id:
            raise Refused("handoff belongs to a different project")
        tid = body["task_id"]
        task = self.task(tid)
        claim = self._claim_for(tid, body["agent_id"], _int(body["assignment_generation"]) or -1)
        if claim["status"] == "stale":
            raise Refused("this assignment expired; renew the claim before publishing")
        if body["repository"] != claim["repository"] or body["branch"] != claim["branch"]:
            raise Refused("repository or branch differs from the assignment")
        work = claim["worktree"]
        review = claim["role"] == "reviewer" or task["spec"]["type"] == "REVIEW"
        allowed_status = ("review_complete",) if review else ("awaiting_verification", "blocked")
        if body["status"] not in allowed_status:
            raise Refused(f"status must be one of {allowed_status}")
        if review and body.get("verdict") not in ("approve", "reject"):
            raise Refused("review handoff needs verdict 'approve' or 'reject'")
        for key in ("base_sha", "head_sha"):
            if gitops.git(work, "cat-file", "-e", f"{body[key]}^{{commit}}", check=False).returncode:
                raise Refused(f"{key} is not a commit in the repository")
        head = gitops.rev(work)
        if body["head_sha"] != head:
            raise Refused("head_sha is not the current tip of the assigned worktree")
        dirty = gitops.dirty_files(work)
        if dirty:
            raise Refused(f"worktree has uncommitted changes (kept as they are): {', '.join(dirty[:10])}")
        if claim["role"] == "reviewer":
            if head != task["head_sha"]:
                raise Refused("a reviewer must review exactly the implemented commit and change nothing")
        else:
            if body["base_sha"] != claim["base_sha"]:
                raise Refused("base_sha differs from the assignment's starting checkpoint")
            if not gitops.is_ancestor(work, claim["base_sha"], head):
                raise Refused("head_sha does not descend from the starting checkpoint (history rewritten?)")
            actual = gitops.changed_files(work, claim["base_sha"], head)
            if sorted(set(body["changed_files"])) != actual:
                raise Refused(f"changed_files does not match git: actual {actual}")
            scope = [] if task["spec"]["type"] == "REVIEW" else task["spec"]["files"]
            outside = [f for f in actual if not any(path_match(f, g) for g in scope)]
            if outside:
                raise Refused(f"files outside the assigned scope: {', '.join(outside)}")
            if body["status"] == "awaiting_verification" and not review and not actual:
                raise Refused("no changes were committed")
        for ev in body.get("evidence_ids", []):
            digits = str(ev).replace("run-", "")
            run = self.store.one("SELECT * FROM runs WHERE id=?", int(digits)) if digits.isdigit() else None
            if not run or run["task_id"] != tid or head not in json.loads(run["checkpoints"]).values():
                raise Refused(f"evidence {ev} does not exist for this task at head_sha")
        return claim

    # ---------- verification and acceptance ----------

    def checkpoints_for(self, tid):
        """Worktrees a task's checks run against (several repositories for cross-repo integration)."""
        task = self.task(tid)
        spec = task["spec"]
        trees = {spec["repository"]: Path(task["worktree"])}
        for repo in spec["repositories"]:
            if repo in trees:
                continue
            source = self.project.repo_path(repo)
            path = Path(task["worktree"] + f"@{repo}")
            gitops.ensure_worktree(source, path, f"harness/{self.project.id}/{tid}@{repo}",
                                   gitops.rev(source, self.project.repos[repo]["baseline"]))
            for dep, dep_repo, head in self.predecessors(tid):
                if dep_repo == repo:
                    conflicts = gitops.merge_into(path, head)
                    if conflicts:
                        raise HarnessError(f"merge conflict with {dep} in {repo}: {', '.join(conflicts)}")
            trees[repo] = path
        return trees

    def run_checks(self, command_ids, worktrees, task_id=None, exact=False, reuse=True):
        results = []
        for cid in command_ids:
            command = self.project.commands[cid]
            try:
                r = self.executor.run(cid, worktrees, task_id, exact=exact, reuse=reuse)
            except Refused as e:
                r = {"status": "SKIPPED", "id": None, "record": {"reason": str(e)}, "reused": False}
            results.append({**r, "command_id": cid, "mandatory": command["mandatory"]})
        return results

    def required_checks(self, tid, spec, trees):
        """The task's declared checks, widened (never narrowed) by tier and dependency impact."""
        commands = list(spec["verify"])
        if spec["tier"] >= 4:  # final acceptance: every mandatory check of every repository checked out
            default = next(iter(self.project.repos))
            return commands + [c for c, d in self.project.commands.items() if d["mandatory"]
                               and c not in commands and (d["repository"] or default) in trees]
        task = self.task(tid)
        if self.project.components and task["base_sha"] and task["head_sha"] != task["base_sha"]:
            impact = ci.plan(self.project, self.store, task["base_sha"], task["head_sha"], spec["repository"],
                             tier=max(2, min(spec["tier"], 4)), cwd=trees[spec["repository"]])
            added = {c["command"]: c["reason"] for c in impact["checks"] if c["command"] not in commands}
            if added:
                self.store.event("checks_widened", task_id=tid, added=added)
                commands += added
        return commands

    def verify(self, tid):
        """Run the task's mandatory checks against its exact candidate and decide the next state."""
        self.require_trust()
        with self.store.tx():
            task = self.task(tid)
            if task["state"] != "AWAITING_VERIFICATION" or self.live_claim(tid):
                raise Refused(f"task {tid} is not waiting for verification")
            if task["spec"]["review"] and task["checks_passed"]:
                raise Refused(f"task {tid} is waiting for an independent review")
            move(self.store, tid, "VERIFYING")
            self.store.set_meta(f"verifier:{tid}", os.getpid())
        spec = task["spec"]
        try:
            trees = self.checkpoints_for(tid)
            head = gitops.rev(trees[spec["repository"]])
            if head != task["head_sha"]:
                raise HarnessError(f"worktree moved to {head[:12]} after the handoff")
            commands = self.required_checks(tid, spec, trees)
            results = self.run_checks(commands, trees, tid, exact=spec["tier"] >= 4)
        except HarnessError as e:
            move(self.store, tid, "BLOCKED", note=str(e))
            return "BLOCKED"
        verdict = aggregate(results) if commands else "EMPTY"
        if verdict == "PASSED" or (verdict == "EMPTY" and (spec["review"] or spec["type"] == "REVIEW")):
            if spec["review"]:
                move(self.store, tid, "AWAITING_VERIFICATION", checks_passed=1,
                     note="checks passed; independent review required")
            else:
                move(self.store, tid, "VERIFIED", checks_passed=1)
        elif verdict == "FAILED":
            report = "\n".join(self.executor.excerpt(r) for r in results if r["status"] != "PASSED")
            with self.store.tx():
                if spec["type"] == "SCRIPT":
                    move(self.store, tid, "FAILED", note=report[:4000])
                    move(self.store, tid, "BLOCKED", note=report[:4000])
                else:
                    self._record_failure(tid, report)
        else:
            why = "; ".join(f"{r['command_id']}: {r['status']} {r['record'].get('reason', '')}"
                            for r in results if r["status"] != "PASSED") or "no mandatory checks"
            move(self.store, tid, "BLOCKED", note=f"{verdict}: {why}")
        self._after_verified(tid)
        return verdict

    def _after_verified(self, tid):
        if self.task(tid)["state"] == "VERIFIED":
            self.accept(tid)
        self.promote()

    def execute_script(self, tid):
        """SCRIPT task: claim as the orchestrator, then its checks are both work and verification."""
        claim = self.claim(tid, "harness-scheduler", role="orchestrator", adapter="local")
        move(self.store, tid, "RUNNING")
        try:
            self.checkpoints_for(tid)
        except HarnessError as e:
            self._end_claim(claim["id"], "failed")
            move(self.store, tid, "BLOCKED", note=str(e))
            return "BLOCKED"
        with self.store.tx():
            move(self.store, tid, "IMPLEMENTED", head_sha=gitops.rev(claim["worktree"]), author="script")
            move(self.store, tid, "AWAITING_VERIFICATION")
            self._end_claim(claim["id"], "completed")
        return self.verify(tid)

    def accept(self, tid):
        """VERIFIED -> ACCEPTED -> COMPLETED, unless a gate still needs the owner."""
        with self.store.tx():
            task = self.task(tid)
            if task["state"] != "VERIFIED":
                return
            pending = [op for op in task["spec"]["approvals"]
                       if not self.authorized(op, tid, task["head_sha"] or "")]
            for op in pending:
                self.request_approval(tid, op, f"task {tid}: {task['spec']['title']}")
            asked = self.store.all("SELECT operation,status FROM approvals WHERE task_id=? AND checkpoint=?",
                                   tid, task["head_sha"] or "")
            if any(a["status"] == "denied" for a in asked):
                move(self.store, tid, "BLOCKED", note="an approval for this checkpoint was denied")
                return
            pending += [a["operation"] for a in asked if a["status"] == "pending" and a["operation"] not in pending]
            if pending:
                move(self.store, tid, "AWAITING_APPROVAL", note=f"needs approval: {', '.join(pending)}")
                return
            move(self.store, tid, "ACCEPTED")
            move(self.store, tid, "COMPLETED")

    # ---------- approvals ----------

    def authorized(self, operation, target, checkpoint=""):
        for p in self.project.preauthorized:
            if p.get("operation") == operation and fnmatchcase(target, p.get("target", "")) \
                    and (not p.get("expires_at") or p["expires_at"] > iso()):
                return True
        return bool(self.store.one(
            "SELECT 1 x FROM approvals WHERE status='approved' AND operation=? AND target=? "
            "AND (checkpoint='' OR checkpoint=?) AND (expires_at IS NULL OR expires_at>?)",
            operation, target, checkpoint, iso()))

    def request_approval(self, tid, operation, reason, scope="task", restrictions=""):
        with self.store.tx() as c:
            task = self.task(tid)
            checkpoint = task["head_sha"] or ""
            existing = c.execute("SELECT id FROM approvals WHERE status='pending' AND operation=? AND target=? "
                                 "AND checkpoint=?", (operation, tid, checkpoint)).fetchone()
            if existing:
                return existing["id"]
            aid = c.execute("INSERT INTO approvals(task_id,operation,scope,target,checkpoint,reason,restrictions,"
                            "status,requested) VALUES(?,?,?,?,?,?,?,'pending',?)",
                            (tid, operation, scope, tid, checkpoint, reason[:2000], restrictions, iso())).lastrowid
            self.store.event("approval_requested", task_id=tid, approval=aid, operation=operation)
            return aid

    def decide(self, approval_id, approve, approver, expires_in=None):
        """Owner only. Agents cannot authorise restricted operations."""
        self._refuse_agent("decide approvals")
        if not approver or self.store.one("SELECT 1 x FROM claims WHERE agent_id=?", approver):
            raise Refused("an agent identity cannot approve")
        with self.store.tx() as c:
            a = self.store.one("SELECT * FROM approvals WHERE id=?", approval_id)
            if not a or a["status"] != "pending":
                raise Refused(f"approval {approval_id} is not pending")
            c.execute("UPDATE approvals SET status=?,approver=?,decided=?,expires_at=? WHERE id=?",
                      ("approved" if approve else "denied", approver, iso(),
                       later(expires_in) if expires_in else None, approval_id))
            self.store.event("approval_decided", approver, a["task_id"], approval=approval_id, approve=approve)
            task = self.task(a["task_id"])
            if task["state"] != "AWAITING_APPROVAL":
                return
            if not approve:
                move(self.store, a["task_id"], "BLOCKED", note=f"{a['operation']} denied by {approver}")
                return
            left = self.store.one("SELECT COUNT(*) n FROM approvals WHERE task_id=? AND status='pending'",
                                  a["task_id"])["n"]
            if not left:
                move(self.store, a["task_id"], "ACCEPTED", approver, "owner")
                move(self.store, a["task_id"], "COMPLETED")
        self.promote()

    def open_human_tasks(self):
        for tid, state in self.states().items():
            spec = self.project.tasks.get(tid)
            if spec and spec["type"] == "HUMAN" and state == "READY":
                with self.store.tx():
                    self.request_approval(tid, "human-action", spec["objective"] or spec["title"])
                    move(self.store, tid, "AWAITING_APPROVAL", note="waiting for the owner")

    def publish_inbox(self, tid):
        """Pick up a handoff file an agent wrote for this task, if any."""
        path = self.project.dir / "inbox" / f"{tid}.json"
        if not path.is_file():
            return None
        try:
            body = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(body, dict) or body.get("task_id") != tid:
                raise Refused("handoff file does not match its task")
            self.submit(body)
            result = "accepted"
        except (ValueError, KeyError, TypeError, HarnessError) as e:
            result = f"rejected: {e}"
        done = self.project.dir / "handoffs" / f"{tid}-{now():%Y%m%dT%H%M%S%f}.json"
        done.parent.mkdir(parents=True, exist_ok=True)
        os.replace(path, done)
        return result

    def write_template(self, tid, path):
        write_json(path, self.template(tid))


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0
