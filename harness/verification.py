"""Exact-checkpoint verification records and evidence validation (remediation COR-01, COR-07, SEC-07).

A task is VERIFIED only through an immutable `verifications` row that binds:
  the task's head commit, every repository checkpoint the checks ran against, the trusted configuration
  hash, the exact list of commands and the run ids that passed.
Acceptance (including automatic acceptance during restart reconciliation) re-validates that row against
the live worktrees and evidence: a moved HEAD, a dirty tree, a changed configuration, a corrupted log or a
rewritten run row all block acceptance and send the task back for re-verification.
"""
import json

from . import gitops
from .util import HarnessError, canonical, iso, path_match

PASSED = "PASSED"


class EvidenceValidator:
    def __init__(self, harness):
        self.h = harness

    def problems(self, run, task_id, checkpoints, command_id=None, trees=None, exact=False, require_clean=True):
        """Why one run cannot serve as evidence for `checkpoints` (empty list: it can). With `trees`, a run from
        another commit still counts when its evidence key equals the key for `checkpoints` (inputs-scoped
        reuse); without them the commit must match exactly."""
        ex = self.h.executor
        if run is None:
            return ["run does not exist"]
        out = []
        if run["status"] != PASSED:
            out.append(f"run-{run['id']:06d} status is {run['status']}")
        if command_id and run["command_id"] != command_id:
            out.append(f"run-{run['id']:06d} is for {run['command_id']}, not {command_id}")
        if run["dirty"]:
            out.append(f"run-{run['id']:06d} ran on uncommitted changes")
        recorded = json.loads(run["checkpoints"])
        mismatch = [repo for repo, sha in checkpoints.items() if recorded.get(repo) != sha]
        if mismatch and trees and command_id in self.h.project.commands:
            from .executor import evidence_key
            try:
                same = evidence_key(self.h.project, command_id, {r: checkpoints[r] for r in recorded if r in checkpoints},
                                    trees, exact) == run["key"] and set(recorded) <= set(checkpoints)
            except HarnessError:
                same = False
            if same:
                mismatch = []
        for repo in mismatch:
            out.append(f"run-{run['id']:06d} ran on {repo}@{str(recorded.get(repo))[:12]}, "
                       f"not {checkpoints[repo][:12]}")
        record = json.loads(run["record"]) if isinstance(run["record"], str) else run["record"]
        if require_clean and record.get("checkout") != "verification":
            out.append(f"run-{run['id']:06d} did not run in a clean harness checkout of the commit")
        command = self.h.project.commands.get(run["command_id"])
        from .executor import definition_hash
        if command is None or record.get("definition") != definition_hash(command):
            out.append(f"run-{run['id']:06d} used a command definition that is no longer trusted")
        failed = ex.superseded_by(run)
        if failed:
            out.append(f"run-{run['id']:06d} is superseded: run-{failed['id']:06d} {failed['status']} later on "
                       "the same inputs")
        raw = dict(run, record=canonical(record))
        if not ex.untampered(raw):
            out.append(f"run-{run['id']:06d} record does not match its recorded digest")
        if not ex.logs_intact(raw):
            out.append(f"run-{run['id']:06d} logs are missing or altered")
        return out

    def run(self, run_id):
        return self.h.store.one("SELECT * FROM runs WHERE id=?", run_id)


def snapshot(trees, allowed_ignored=None):
    """{repo: head} plus dirty files for every checkout. With `allowed_ignored` (a list), ignored files other
    than known caches and those globs count as dirty too: verification must see only the commit."""
    heads = {repo: gitops.rev(path) for repo, path in trees.items()}
    dirty = {}
    for repo, path in trees.items():
        found = gitops.dirty_files(path)
        if allowed_ignored is not None:
            found += [f"{f} (ignored)" for f in gitops.ignored_files(path, allowed_ignored)]
        if found:
            dirty[repo] = found
    return heads, dirty


def record(h, tid, head, checkpoints, commands, results, verdict):
    with h.store.tx() as c:
        vid = c.execute(
            "INSERT INTO verifications(task_id,head_sha,checkpoints,trust_hash,commands,run_ids,verdict,created) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (tid, head, canonical(checkpoints), h.project.trust_hash(), canonical(list(commands)),
             canonical([r.get("id") for r in results]), verdict, iso())).lastrowid
        h.store.event("verification_recorded", task_id=tid, verification=vid, head=head, verdict=verdict)
    return vid


def latest(h, tid):
    return h.store.one("SELECT * FROM verifications WHERE task_id=? ORDER BY id DESC LIMIT 1", tid)


def revalidate(h, tid):
    """Problems that stop a VERIFIED task from being accepted at its current exact checkpoint."""
    task = h.task(tid)
    v = latest(h, tid)
    spec = task["spec"]
    if v is None or v["verdict"] != PASSED:
        return ["no passing verification record"]
    out = []
    if v["head_sha"] != task["head_sha"]:
        out.append("verification is for a different head than the task's candidate")
    if v["trust_hash"] != h.project.trust_hash():
        out.append("configuration changed since verification")
    checkpoints = json.loads(v["checkpoints"])
    try:
        trees = h.checkpoints_for(tid, create=False)
        heads, _ = snapshot(trees)  # uncommitted or ignored files after verification do not change the commit
    except HarnessError as e:
        return out + [f"cannot inspect the candidate worktree: {e}"]
    for repo, sha in checkpoints.items():
        if heads.get(repo) != sha:
            out.append(f"{repo} moved from {sha[:12]} to {str(heads.get(repo))[:12]} after verification")
    if heads.get(spec["repository"]) != task["head_sha"]:
        out.append("task worktree HEAD is not the verified candidate")
    validator = EvidenceValidator(h)
    commands = json.loads(v["commands"])
    run_ids = json.loads(v["run_ids"])
    for cid, rid in zip(commands, run_ids):
        command = h.project.commands.get(cid)
        if command is None:
            out.append(f"verified command {cid} is no longer in the manifest")
            continue
        if not command["mandatory"]:
            continue
        run = validator.run(rid) if rid else None
        relevant = {r: checkpoints[r] for r in (json.loads(run["checkpoints"]) if run else {}) if r in checkpoints} \
            or checkpoints
        out += validator.problems(run, tid, relevant, cid, trees, spec["tier"] >= 4)
    return out


def protected_changes(h, changed):
    """Changed files that touch trusted verification machinery (SEC-07)."""
    patterns = list(h.project.protected_paths)
    for cid, pins in h.executor.trust.get("pins", {}).items():
        patterns += list(pins)
    return sorted({f for f in changed if any(path_match(f, p) for p in patterns)})
