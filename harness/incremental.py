"""Dependency-aware incremental verification: decide, explain and measure evidence reuse.

For each required check the harness either reuses an earlier pass or runs it, and says why, using only
deterministic inputs: the evidence key's recorded components (command definition, relevant content,
platform, Python version, passed-through environment), git diffs between the evidence's checkpoint and the
candidate, the checkout the evidence came from, and its integrity. Nothing here can make a check pass; it
only avoids repeating a check whose inputs are unchanged, and states the reason when it cannot.
"""
import json
import time

from . import ci, gitops, graph
from .executor import evidence_key, key_parts, relevant, scope
from .util import HarnessError

PART_REASONS = {"closure": "component dependency map changed",
                "definition": "command definition changed (re-trusted manifest)",
                "python": "Python version differs", "platform": "operating system or machine differs",
                "env": "a passed-through environment value changed", "command": "different command",
                "content": "relevant content changed"}


def _latest_pass(h, command_id):
    rows = h.store.all("SELECT * FROM runs WHERE command_id=? AND status='PASSED' ORDER BY id DESC LIMIT 20",
                       command_id)
    for row in rows:
        if json.loads(row["record"]).get("checkout") == "verification":
            return row
    return rows[0] if rows else None


def decide(h, command_id, trees, exact=False):
    """{command, decision: reuse|run, reasons, prior_run}. `trees` are the checkouts being asked about."""
    checkpoints = {repo: gitops.rev(path) for repo, path in trees.items()}
    key = evidence_key(h.project, command_id, checkpoints, trees, exact)
    inputs_key = evidence_key(h.project, command_id, checkpoints, trees, False) if exact else key
    # The executor never reuses for these, so the plan must not promise it.
    blocked = []
    if h.project.commands[command_id]["modifies_files"]:
        blocked.append("the command modifies files, so it always runs")
    dirty = sorted(f for path in trees.values() for f in gitops.dirty_files(path))
    if dirty:
        blocked.append(f"uncommitted changes: {', '.join(dirty[:10])}")
    prior = h.executor.reusable(key, inputs_key)
    if prior and not blocked:
        return {"command": command_id, "decision": "reuse", "prior_run": prior["id"],
                "reasons": [f"run-{prior['id']:06d} has the same evidence key "
                            f"({scope(h.project, command_id, trees, exact).replace('-', ' ')}); logs and digest intact"]}
    last = _latest_pass(h, command_id)
    failed = h.executor.newest_failure(command_id, (key, inputs_key))
    if failed and last and failed["id"] < last["id"]:
        failed = None  # a later pass replaced it
    if failed:
        blocked.insert(0, f"run-{failed['id']:06d} {failed['status']} on these inputs; a fresh verification "
                          "pass is required")
    if last is None:
        return {"command": command_id, "decision": "run", "prior_run": None,
                "reasons": blocked + ["no earlier pass"]}
    record = json.loads(last["record"])
    reasons = []
    if record.get("checkout") != "verification":
        reasons.append("earlier pass did not run in a clean harness checkout")
    if last["dirty"]:
        reasons.append("earlier pass ran on uncommitted changes")
    if not h.executor.untampered(last) or not h.executor.logs_intact(last):
        reasons.append("earlier evidence is corrupted (digest or logs)")
    old = record.get("key_parts") or {}
    had_parts = bool(old)
    new = key_parts(h.project, command_id, checkpoints, trees, exact)
    if old and old.get("policy") != new.get("policy"):
        reasons.append(f"evidence key policy changed (v{old.get('policy', 1)} -> v{new['policy']}); older evidence "
                       "is not comparable")
        old = {}
    for part in ("definition", "python", "platform", "content", "closure"):
        if old and old.get(part) != new.get(part):
            reasons.append(PART_REASONS[part] + _files(h, last, checkpoints, trees, part, command_id))
    if old and old.get("env") != new.get("env"):
        vars_ = sorted(k for k in set(old.get("env_vars", {})) | set(new.get("env_vars", {}))
                       if old.get("env_vars", {}).get(k) != new.get("env_vars", {}).get(k))
        tools = sorted(k for k in set(old.get("tools", {})) | set(new.get("tools", {}))
                       if old.get("tools", {}).get(k) != new.get("tools", {}).get(k))
        detail = ([f"inherited variables {vars_}"] if vars_ else []) + ([f"program identity {tools}"] if tools else [])
        reasons.append("execution environment changed" + (f": {', '.join(detail)}" if detail else
                                                          " (passthrough, command env or isolation policy)"))
    if old and old.get("scope") != new.get("scope"):
        reasons.append(f"evidence scope differs ({old.get('scope')} -> {new.get('scope')})")
    if not had_parts:
        reasons.append("earlier pass predates recorded key components; conservative re-run")
    reasons = blocked + reasons
    return {"command": command_id, "decision": "run", "prior_run": last["id"],
            "reasons": reasons or ["evidence key differs"]}


def _files(h, run, checkpoints, trees, part, cid):
    if part != "content":
        return ""
    old = json.loads(run["checkpoints"])
    changed = []
    for repo, sha in checkpoints.items():
        if repo in old and old[repo] != sha:
            try:
                files = gitops.changed_files(trees[repo], old[repo], sha)
            except HarnessError:
                return ": diff unavailable"
            if h.project.commands[cid]["inputs"]:
                files = [f for f in files if relevant(h.project, cid, f, repo)]
            changed += files
    return (": " + ", ".join(changed[:10]) + (" …" if len(changed) > 10 else "")) if changed else ""


def plan(h, command_ids, trees, exact=False):
    decisions = [decide(h, c, trees, exact) for c in command_ids]
    return {"available": len(h.project.commands), "selected": len(command_ids),
            "to_reuse": sum(d["decision"] == "reuse" for d in decisions),
            "to_run": sum(d["decision"] == "run" for d in decisions), "decisions": decisions}


def _repository_trees(h, spec):
    """The repositories' own checkouts (what `checks run` tests) for a task's repositories."""
    return {r: h.project.repo_path(r) for r in dict.fromkeys([spec["repository"], *spec["repositories"]])}


def task_plan(h, tid):
    """`checks plan TASK`. An unfinished task is planned against its candidate worktree, which is what
    `checks verify` runs. A completed task will not be verified again, so the useful question is whether its
    checks are still proven for the repository as it is now; its acceptance is reported as history."""
    task = h.task(tid)
    spec = task["spec"]
    out = {"task": tid, "state": task["state"], "declared": spec["verify"]}
    if not (task["head_sha"] and task["worktree"]):
        return out
    finished = task["state"] == "COMPLETED"
    trees = _repository_trees(h, spec) if finished else h.checkpoints_for(tid, create=False)
    out["evaluated"] = {"checkout": "current repository checkout" if finished else "task candidate worktree",
                        "checkpoints": {repo: gitops.rev(path) for repo, path in trees.items()}}
    commands = h.required_checks(tid, spec, trees)
    out["incremental"] = plan(h, commands, trees, exact=spec["tier"] >= 4)
    if finished:
        v = h.store.one("SELECT run_ids FROM verifications WHERE task_id=? AND verdict='PASSED' "
                        "ORDER BY id DESC LIMIT 1", tid)
        out["accepted"] = {"commit": task["head_sha"], "runs": json.loads(v["run_ids"]) if v else [],
                           "in_current_checkout": gitops.is_ancestor(trees[spec["repository"]], task["head_sha"],
                                                                     "HEAD"),
                           "note": "historical acceptance of that commit; it does not show that the current "
                                   "checkout is correct"}
    elif h.project.components:
        out["impact"] = ci.plan(h.project, h.store, task["base_sha"], task["head_sha"], spec["repository"],
                                cwd=task["worktree"])
    return out


def unproven_acceptances(h):
    """{task: [reasons]} for completed tasks whose mandatory checks have no applicable pass for the current
    repository checkout. Read-only: acceptance history and evidence records are never changed."""
    out, seen = {}, {}
    for tid, spec in h.project.tasks.items():
        row = h.store.one("SELECT state FROM tasks WHERE id=?", tid)
        if not row or row["state"] != "COMPLETED" or spec["type"] == "HUMAN":
            continue
        v = h.store.one("SELECT commands FROM verifications WHERE task_id=? AND verdict='PASSED' "
                        "ORDER BY id DESC LIMIT 1", tid)
        if not v:
            continue
        exact, reasons = spec["tier"] >= 4, []
        for cid in json.loads(v["commands"]):
            command = h.project.commands.get(cid)
            if command is None:
                reasons.append(f"{cid}: no longer in the manifest")
            elif command["mandatory"]:
                try:
                    trees = _repository_trees(h, spec)
                    at = (cid, tuple(trees), exact)
                    if at not in seen:
                        seen[at] = decide(h, cid, trees, exact)
                    if seen[at]["decision"] != "reuse":
                        reasons.append(f"{cid}: {seen[at]['reasons'][0]}")
                except (HarnessError, OSError) as e:
                    reasons.append(f"{cid}: cannot inspect the checkout: {e}")
        if reasons:
            out[tid] = reasons
    return out


def measure(h, tid, commands, results, started, decisions):
    """Actual outcome of one verification: counts are of what happened, never projections."""
    executed = [r for r in results if r.get("id") and not r.get("reused")]
    reused = [r for r in results if r.get("reused")]
    invalidated = [{"command": d["command"], "prior_run": d["prior_run"], "reasons": d["reasons"]}
                   for d in decisions if d["decision"] == "run" and d["prior_run"]]
    m = {"task_id": tid, "checks_available": len(h.project.commands), "checks_selected": len(commands),
         "checks_executed": len(executed), "checks_reused": len(reused),
         "checks_skipped_or_refused": len([r for r in results if not r.get("id")]),
         "evidence_invalidated": invalidated, "seconds": round(time.monotonic() - started, 3),
         "executed_seconds": round(sum(_dur(r) for r in executed), 3)}
    h.store.event("verification_metrics", task_id=tid, **{k: v for k, v in m.items() if k != "task_id"})
    return m


def _dur(r):
    from datetime import datetime
    try:
        return (datetime.fromisoformat(r["finished"]) - datetime.fromisoformat(r["started"])).total_seconds()
    except (TypeError, ValueError, KeyError):
        return 0.0


def totals(h):
    """Aggregated verification metrics recorded so far (measured, not projected)."""
    rows = [e["data"] for e in h.store.events(limit=100000) if e["kind"] == "verification_metrics"]
    keys = ("checks_selected", "checks_executed", "checks_reused", "checks_skipped_or_refused")
    out = {k: sum(r.get(k, 0) for r in rows) for k in keys}
    out.update(verifications=len(rows), evidence_invalidated=sum(len(r.get("evidence_invalidated", [])) for r in rows),
               executed_seconds=round(sum(r.get("executed_seconds", 0) for r in rows), 3))
    return out


def reassessment(h, since, repo=None):
    """Targeted reassessment packet: what changed since `since`, which tasks and checks it affects, and which
    earlier verification evidence still applies -- so a reviewer examines the change, not the whole project."""
    repo = repo or next(iter(h.project.repos))
    cwd = h.project.repo_path(repo)
    head = gitops.rev(cwd)
    changed = gitops.changed_files(cwd, gitops.rev(cwd, since), head)
    impact = ci.plan(h.project, h.store, since, head, repo, tier=3, files=changed)
    affected, unaffected = [], []
    for tid, spec in h.project.tasks.items():
        if spec["repository"] != repo and repo not in spec["repositories"]:
            continue
        hits = [f for f in changed if any(gitops_match(f, g) for g in spec["files"])]
        checks = set(spec["verify"]) & {c["command"] for c in impact["checks"]}
        last = h.store.one("SELECT id, head_sha, verdict FROM verifications WHERE task_id=? ORDER BY id DESC LIMIT 1",
                           tid)
        entry = {"task": tid, "title": spec["title"], "last_verification": last}
        if hits or checks or impact["conservative_reasons"]:
            entry["why"] = ([f"changed in scope: {hits[:10]}"] if hits else []) + \
                           ([f"selected checks: {sorted(checks)}"] if checks else []) + \
                           ([f"conservative: {impact['conservative_reasons'][:3]}"]
                            if impact["conservative_reasons"] and not hits and not checks else [])
            affected.append(entry)
        else:
            unaffected.append(entry)
    downstream = sorted({t for a in affected for t, s in h.project.tasks.items()
                         if a["task"] in graph.ancestors(h.project, t)} - {a["task"] for a in affected})
    return {"since": since, "head": head, "changed_files": changed, "impact": {
                "checks": impact["checks"], "omitted_reasons": impact["omitted_reasons"],
                "conservative_reasons": impact["conservative_reasons"]},
            "affected_tasks": affected, "downstream_tasks": downstream, "unaffected_tasks": unaffected,
            "instruction": "Review only the changed files and affected tasks; earlier evidence for unaffected "
                           "tasks remains valid unless the conservative reasons say otherwise."}


def gitops_match(path, glob):
    from .util import path_match
    return path_match(path, glob)
