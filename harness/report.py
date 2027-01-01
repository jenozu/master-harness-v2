"""Layer F: status, metrics, export and recovery import."""
import json

from . import graph
from .util import Refused, iso, now

ACTIVE = ("CLAIMED", "RUNNING", "IMPLEMENTED", "AWAITING_VERIFICATION", "VERIFYING")


def status(h):
    from . import incremental
    unproven = incremental.unproven_acceptances(h)
    rows = {r["id"]: r for r in h.store.all("SELECT * FROM tasks")}
    phases = {}
    for pid, p in h.project.phases.items():
        states = [rows[t]["state"] for t, s in h.project.tasks.items() if s["phase"] == pid and t in rows]
        live = [s for s in states if s != "CANCELLED"]
        if live and all(s == "COMPLETED" for s in live):
            verdict = "completed"
        elif any(s in ACTIVE for s in live):
            verdict = "active"
        elif any(s in ("BLOCKED", "FAILED", "AWAITING_APPROVAL", "INTERRUPTED") for s in live):
            verdict = "blocked"
        else:
            verdict = "pending"
        phases[pid] = {"name": p["name"], "status": verdict, "completed": live.count("COMPLETED"),
                       "total": len(live)}
    states = {t: rows[t]["state"] for t in h.project.tasks if t in rows}
    live = [s for s in states.values() if s != "CANCELLED"]
    tasks = []
    for tid, spec in h.project.tasks.items():
        row = rows.get(tid)
        if not row:
            continue
        tasks.append({"id": tid, "title": spec["title"], "type": spec["type"], "phase": spec["phase"],
                      "state": row["state"], "depends_on": list(graph.edges(h.project, tid)),
                      "branch": row["branch"], "base_sha": row["base_sha"], "head_sha": row["head_sha"],
                      "note": row["note"], "unproven_now": unproven.get(tid, [])})
    return {
        "project": h.project.id, "generated": iso(), "trusted": h.trusted(),
        "paused": bool(h.store.get_meta("paused")),
        "verified_completion": {"completed": live.count("COMPLETED"), "total": len(live)},
        "accepted_but_unproven_now": sorted(unproven),
        "implemented_not_accepted": sum(graph.LEVEL.get(s, 0) in (1, 2) for s in live),
        "phases": phases, "tasks": tasks,
        "agents": h.store.all("SELECT task_id,agent_id,role,status,branch,worktree,expires_at,adapter "
                              "FROM claims WHERE status IN ('active','stale')"),
        "approvals": h.store.all("SELECT * FROM approvals WHERE status='pending'"),
        "running_commands": h.store.all("SELECT id,task_id,command_id,started FROM runs WHERE status='RUNNING'"),
        "recent_handoffs": h.store.all("SELECT task_id,agent_id,accepted,reason,created FROM handoffs "
                                       "ORDER BY id DESC LIMIT 8"),
        "failed_runs": h.store.all("SELECT id,task_id,command_id,status,finished FROM runs "
                                   "WHERE status NOT IN ('PASSED','RUNNING') ORDER BY id DESC LIMIT 8"),
        "ready": [t for t, s in states.items() if s == "READY"],
    }


def metrics(h):
    """Only what can be counted locally. No token or cost figures: the harness cannot observe them."""
    def n(sql, *args):
        return h.store.one(f"SELECT COUNT(*) n FROM {sql}", *args)["n"]

    def span(kind_from, kind_to):
        r = h.store.one("SELECT MIN(at) a, MAX(at) b FROM events")
        if not r["a"]:
            return 0.0
        from datetime import datetime
        return round((datetime.fromisoformat(r["b"]) - datetime.fromisoformat(r["a"])).total_seconds(), 1)

    from datetime import datetime
    waits = [(datetime.fromisoformat(a["decided"]) if a["decided"] else now())
             - datetime.fromisoformat(a["requested"]) for a in h.store.all("SELECT * FROM approvals")]
    from . import incremental
    verification_totals = incremental.totals(h)
    return {
        "ai_assignments": n("claims WHERE role<>'orchestrator'"),
        "deterministic_assignments": n("claims WHERE role='orchestrator'"),
        "local_commands_executed": n("runs"),
        "verification_results_reused": n("events WHERE kind='evidence_reused'"),
        "failed_executions": n("runs WHERE status NOT IN ('PASSED','RUNNING')"),
        "recovery_events": n("events WHERE kind IN ('recovered','run_interrupted','claim_stale')"),
        "human_decisions": n("approvals WHERE status<>'pending'"),
        "approval_wait_seconds": round(sum(w.total_seconds() for w in waits), 1),
        "elapsed_seconds_first_to_last_event": span(None, None),
        "verification": verification_totals,
    }


def continuation(h):
    """Per unfinished task: everything a different provider (or person) needs to resume from persisted state
    alone, without any earlier conversation."""
    from . import gitops
    out = []
    for tid, spec in h.project.tasks.items():
        row = h.store.one("SELECT * FROM tasks WHERE id=?", tid)
        if not row or row["state"] in ("COMPLETED", "CANCELLED"):
            continue
        last = h.store.one("SELECT body FROM handoffs WHERE task_id=? AND accepted=1 ORDER BY id DESC LIMIT 1", tid)
        claim = h.live_claim(tid)
        work = row["worktree"]
        uncommitted = gitops.dirty_files(work) if work and __import__("os").path.isdir(work) else []
        out.append({"task_id": tid, "title": spec["title"], "state": row["state"], "generation": row["generation"],
                    "attempts": row["attempts"], "branch": row["branch"], "worktree": work,
                    "base_sha": row["base_sha"], "head_sha": row["head_sha"], "uncommitted_files": uncommitted,
                    "note": row["note"], "live_claim": {k: claim[k] for k in ("agent_id", "status", "adapter",
                                                                              "generation")} if claim else None,
                    "last_accepted_handoff": json.loads(last["body"]) if last else None,
                    "resume": "claim it again; the same branch and worktree (with any uncommitted work) are reused"
                    if row["state"] == "READY" else "see note"})
    return out


def export(h):
    from .executor import redact_obj
    return redact_obj({"export_version": 1, "authoritative": False, "exported_at": iso(), "status": status(h),
                       "metrics": metrics(h), "continuation": continuation(h),
                       "handoffs": [json.loads(r["body"]) for r in
                                    h.store.all("SELECT body FROM handoffs WHERE accepted=1 ORDER BY id")]})


def restore(h, data):
    """Recovery import after the database is lost. Only into a fresh state.

    Completion is never restored as fact: tasks come back to be re-verified. Branches and
    worktrees are remembered so existing work is reused instead of rebuilt.
    """
    h.require_trust()
    if data.get("export_version") != 1 or data.get("status", {}).get("project") != h.project.id:
        raise Refused("not an export of this project")
    if h.store.one("SELECT COUNT(*) n FROM claims")["n"] or h.store.one("SELECT COUNT(*) n FROM runs")["n"]:
        raise Refused("the current database already has history; an export never overrides live state")
    h.sync()
    restored = []
    with h.store.tx() as c:
        for t in data["status"]["tasks"]:
            if t["id"] in h.project.tasks and t["branch"]:
                repo = h.project.repo_path(h.project.tasks[t["id"]]["repository"])
                from . import gitops
                if gitops.git(repo, "rev-parse", "--verify", "-q", f"refs/heads/{t['branch']}",
                              check=False).returncode == 0:
                    c.execute("UPDATE tasks SET branch=?,base_sha=?,note=? WHERE id=?",
                              (t["branch"], t["base_sha"], f"restored from export; was {t['state']}", t["id"]))
                    restored.append(t["id"])
        h.store.event("restored_from_export", "owner", tasks=restored, exported_at=data["exported_at"])
    return restored
