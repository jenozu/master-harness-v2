"""The orchestration engine: trust, plan sync, claims, leases, locks, handoffs, verification, approvals.

Every check-then-write happens inside one BEGIN IMMEDIATE transaction.
"""
import json
import time
from contextlib import contextmanager
import os
import uuid
from fnmatch import fnmatchcase
from pathlib import Path

from . import authz, ci, contracts, gitops, graph, hosted_ci, incremental, verification
from .config import ID_RE, Project
from .db import Store
from .executor import Executor, aggregate, pin_hashes, reconcile_runs, redact_obj, resolve, safe_path
from .state import move
from .util import (HarnessError, Refused, canonical, globs_overlap, identity_alive, iso, later, now, path_match,
                   pid_alive, process_start, sha, write_json)

# Spec section 16 (remediation COR-03): every mandatory field, typed.
HANDOFF_FIELDS = {
    "schema_version": int, "project_id": str, "phase_id": str, "task_id": str, "agent_id": str,
    "session_id": str, "assignment_generation": int, "status": str, "repository": str, "branch": str,
    "worktree": str, "base_sha": str, "head_sha": str, "changed_files": list, "contracts_changed": list,
    "tests_executed": list, "evidence_ids": list, "known_limitations": list, "unresolved_defects": list,
    "dependencies": list, "blockers": list, "recommended_next_tasks": list, "required_human_decisions": list,
    "requires_human": bool, "recovery_instructions": str,
}
HANDOFF_REQUIRED = tuple(HANDOFF_FIELDS)
# Windows and (by default) macOS filesystems ignore case; Linux does not (D13).
CASE_INSENSITIVE_FS = os.name == "nt" or __import__("sys").platform == "darwin"


class ResourceBusy(Refused):
    """A declared command resource is held by another verification; try again later."""


class Harness:
    def __init__(self, root):
        self.project = Project(root)
        self.store = Store(self.project.dir / "state.db")
        self.executor = Executor(self.project, self.store)
        self.owner = authz.OwnerRecord(self.store)
        self.executor.authorize = lambda op, target: self.authorized(op, target, "")
        self._load_trust_record()

    def close(self):
        self.store.close()

    # ---------- trust and plan ----------

    @staticmethod
    def _refuse_agent(what):
        """Convenience guard only; the real boundary is the owner signature (see authz)."""
        if os.environ.get("HARNESS_AGENT_ID"):
            raise Refused(f"an agent session may not {what}")

    def trust_record(self):
        return self.store.get_meta("trust_record")

    def _load_trust_record(self):
        rec = self.trust_record()
        self.executor.trust = rec["record"] if rec and self.trusted() else {}

    def trusted(self):
        """The current configuration hash was signed by the bound owner key."""
        rec = self.trust_record()
        if not rec or rec["record"].get("trust_hash") != self.project.trust_hash():
            return False
        if rec["record"].get("project") != self.project.id:
            return False
        return self.owner.verify(rec["record"], rec.get("signature", ""))

    def require_trust(self):
        self.project.load()
        if not self.trusted():
            raise Refused("project.json, commands.json or plan.json changed since the owner trusted them "
                          "(or were never trusted, or the trust signature is invalid). Review them, then run "
                          "`harness trust`.")
        self._load_trust_record()

    def trust_statement(self):
        """What the owner signs: the configuration hash, every command definition, its resolved executable
        and the content hash of each script it runs."""
        self.project.load()
        control = self.project.repo_path(next(iter(self.project.repos)))
        forbidden = [str(p) for p in self.project.extra_forbidden_paths()] + [str(self.project.root)]
        path_env = safe_path(os.environ.get("PATH", ""), forbidden)
        executables, pins, high_risk = {}, {}, []
        from .executor import definition_hash
        for cid, c in self.project.commands.items():
            repo = self.project.repo_path(c["repository"]) if c["repository"] else control
            first = c["argv"][0]
            if "/" not in first and "\\" not in first:
                exe = resolve(c, repo, path_env)
                if exe:
                    executables[cid] = os.path.normcase(os.path.realpath(exe))
            pins[cid] = pin_hashes(c, repo)
            if c["network"] or c["requires_credentials"]:
                high_risk.append(cid)
        return {"kind": "trust", "project": self.project.id, "trust_hash": self.project.trust_hash(),
                "commands": {cid: definition_hash(c) for cid, c in self.project.commands.items()},
                "executables": executables, "pins": pins, "high_risk_commands": high_risk, "at": iso()}

    def trust(self, signer):
        """Owner only: sign the current configuration, command manifest and plan."""
        self._refuse_agent("trust the project configuration")
        authz.require_signer(signer, "trust the project configuration")
        statement = self.trust_statement()
        self.owner.bind(signer, self.project.id)
        signature = signer.sign(statement)
        self.store.set_meta("trust_record", {"record": statement, "signature": signature})
        self.store.set_meta("trust_hash", statement["trust_hash"])
        self.store.event("trusted", "owner", digest=statement["trust_hash"], fingerprint=signer.fingerprint)
        self._load_trust_record()
        self.sync()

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
            self._snapshot_model(c)
        self.promote()

    def _snapshot_model(self, c):
        """Normalized, foreign-keyed copy of the trusted project model (Candidate B design, adopted)."""
        pid = self.project.id
        c.execute("INSERT INTO projects(id,trust_hash,owner_fingerprint,manifest_hash,updated) VALUES(?,?,?,?,?) "
                  "ON CONFLICT(id) DO UPDATE SET trust_hash=excluded.trust_hash,"
                  "owner_fingerprint=excluded.owner_fingerprint,manifest_hash=excluded.manifest_hash,"
                  "updated=excluded.updated",
                  (pid, self.project.trust_hash(), self.owner.fingerprint(), sha(self.project.commands), iso()))
        c.execute("DELETE FROM repositories WHERE project_id=?", (pid,))
        c.execute("DELETE FROM phase_dependencies WHERE project_id=?", (pid,))
        c.execute("DELETE FROM phases WHERE project_id=?", (pid,))
        c.execute("DELETE FROM task_dependencies")
        for name, r in self.project.repos.items():
            c.execute("INSERT INTO repositories VALUES(?,?,?,?)", (pid, name, str(r["path"]), r["baseline"]))
        for ph, p in self.project.phases.items():
            c.execute("INSERT INTO phases VALUES(?,?,?)", (pid, ph, p["name"]))
        for ph, p in self.project.phases.items():
            for d in p["depends_on"]:
                c.execute("INSERT INTO phase_dependencies VALUES(?,?,?)", (pid, ph, d))
        for tid, spec in self.project.tasks.items():
            for d in spec["depends_on"]:
                c.execute("INSERT INTO task_dependencies VALUES(?,?,?)", (tid, d["task"], d["kind"]))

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
                if not task["checks_passed"]:  # even with no declared verify: tier and impact may add checks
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
                "heartbeat_at,repository,branch,worktree,base_sha,pid,adapter,pid_start) "
                "VALUES(?,?,?,?,?,'active',?,?,?,?,?,?,?,?,?,?)",
                (tid, agent_id, session_id or uuid.uuid4().hex, generation, role, iso(), later(lease), iso(),
                 spec["repository"], branch, worktree, task["base_sha"],
                 os.getpid() if role == "orchestrator" else None, adapter,
                 process_start(os.getpid()) if role == "orchestrator" else None)).lastrowid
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
            if isinstance(e, gitops.WorktreeQuarantined):
                self.quarantine(tid, "worktree", str(e))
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
        expected = task["head_sha"] if claim["role"] == "reviewer" else None
        path = gitops.ensure_worktree(repo, claim["worktree"], claim["branch"], task["base_sha"] or baseline,
                                      expected_heads=self._acceptable_heads(task, claim),
                                      fresh_only=task["base_sha"] is None)
        if expected and gitops.rev(path) != expected:
            raise HarnessError(f"review worktree is at {gitops.rev(path)[:12]}, not the candidate {expected[:12]}")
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

    def _acceptable_heads(self, task, claim):
        """Commits an existing worktree may legitimately be at when it is reused (COR-06). Anything else is a
        foreign or rewritten checkout: it is quarantined, never silently adopted."""
        heads = {h for h in (task["base_sha"], task["head_sha"]) if h}
        for r in self.store.all("SELECT body FROM handoffs WHERE task_id=? AND accepted=1", task["id"]):
            heads.add(json.loads(r["body"]).get("head_sha"))
        return heads or None

    def quarantine(self, tid, kind, detail):
        with self.store.tx() as c:
            c.execute("INSERT INTO quarantine(task_id,kind,detail,created) VALUES(?,?,?,?)", (tid, kind, detail, iso()))
            self.store.event("quarantined", task_id=tid, category=kind, detail=detail)

    def _claim_for(self, tid, agent_id, generation=None):
        claim = self.live_claim(tid)
        if not claim or claim["agent_id"] != agent_id or (generation and claim["generation"] != generation):
            raise Refused(f"agent {agent_id} does not hold the current assignment of task {tid} "
                          "(stale or released)")
        return claim

    def _end_claim(self, claim_id, status):
        with self.store.tx() as c:
            c.execute("UPDATE claims SET status=? WHERE id=?", (status, claim_id))

    def renew(self, tid, agent_id, lease=None, pid=None, generation=None):
        with self.store.tx() as c:
            claim = self._claim_for(tid, agent_id, generation)
            if claim["status"] == "stale" and claim["pid"] and not identity_alive(claim["pid"], claim["pid_start"]):
                raise Refused(f"task {tid}: the lease expired and its worker process is gone; recover it")
            c.execute("UPDATE claims SET status='active',heartbeat_at=?,expires_at=?,pid=COALESCE(?,pid),"
                      "pid_start=COALESCE(?,pid_start) WHERE id=?",
                      (iso(), later(lease or self.project.limits["lease_seconds"]), pid,
                       process_start(pid) if pid else None, claim["id"]))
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
            dead = claim["pid"] and not identity_alive(claim["pid"], claim["pid_start"])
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
        summary = {"interrupted_runs": reconcile_runs(self.store), "stale_claims": [], "recovered": [],
                   "orphaned_runs": list(reconcile_runs.orphans)}
        for claim in self.store.all("SELECT * FROM claims WHERE status IN ('active','stale')"):
            tid = claim["task_id"]
            if tid in tracked:
                continue
            gone = claim["pid"] and not identity_alive(claim["pid"], claim["pid_start"])
            if claim["role"] == "orchestrator" and gone:
                self._end_claim(claim["id"], "interrupted")
                move(self.store, tid, "INTERRUPTED", note="scheduler stopped during execution")
                move(self.store, tid, "READY", note="will re-run")
                summary["recovered"].append(tid)
            elif gone and claim["role"] != "orchestrator":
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
        for r in self.store.all("SELECT id FROM tasks WHERE state IN ('VERIFIED','ACCEPTED')"):
            self.finalize(r["id"])
        # Waiting on the owner with nothing pending (e.g. hosted checks turned red after the last decision, or an
        # approval expired): re-apply the predicate so the task waits for the right reason.
        for r in self.store.all("SELECT t.id FROM tasks t WHERE t.state='AWAITING_APPROVAL' AND NOT EXISTS "
                                "(SELECT 1 FROM approvals a WHERE a.task_id=t.id AND a.status='pending')"):
            self.finalize(r["id"])
        self.promote()
        return summary

    def _verifier_alive(self, tid):
        v = self.store.get_meta(f"verifier:{tid}")
        if isinstance(v, int):
            v = {"pid": v}
        return bool(v) and v.get("pid") != os.getpid() and identity_alive(v.get("pid"), v.get("start"))

    def orphaned(self, tid):
        return [o for o in reconcile_runs.orphans if o["task_id"] == tid]

    # ---------- handoffs ----------

    def template(self, tid):
        claim, task = self.live_claim(tid), self.task(tid)
        if not claim:
            raise Refused(f"task {tid} has no live claim")
        head = gitops.rev(claim["worktree"])
        body = {"schema_version": 1, "project_id": self.project.id, "task_id": tid, "phase_id": task["phase"],
                "agent_id": claim["agent_id"], "session_id": claim["session_id"],
                "assignment_generation": claim["generation"],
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
            try:
                claim = self._validate(body)
            except Refused:
                raise
            except Exception as e:  # noqa: BLE001 - any malformed input is a recorded rejection, never a crash
                raise Refused(f"malformed handoff: {type(e).__name__}: {str(e)[:200]}")
        except Refused as e:
            with self.store.tx() as c:
                c.execute("INSERT INTO handoffs(task_id,generation,agent_id,accepted,reason,body,created) "
                          "VALUES(?,?,?,0,?,?,?)", (tid, _int(body.get("assignment_generation")), agent,
                                                    redact_obj(str(e))[:4000], _safe_canonical(body), iso()))
                self.store.event("handoff_rejected", agent or "unknown", tid, reason=str(e))
            raise
        body = redact_obj(body)  # D8: notes, events and approval reasons derive from it
        with self.store.tx() as c:
            claim = self._claim_for(tid, agent, body["assignment_generation"])  # re-check under the lock
            c.execute("INSERT INTO handoffs(task_id,generation,agent_id,accepted,reason,body,created) "
                      "VALUES(?,?,?,1,'',?,?)", (tid, claim["generation"], agent, canonical(redact_obj(body)),
                                                   iso()))
            self._end_claim(claim["id"], "completed")
            self.store.event("handoff_accepted", agent, tid, head=body["head_sha"])
            task = self.task(tid)
            if claim["role"] == "reviewer":
                if body["verdict"] == "approve":
                    prior = verification.latest(self, tid)
                    keep = prior if prior and prior["verdict"] == "PASSED" and prior["head_sha"] == task["head_sha"] \
                        else None
                    if not keep:  # D1: a review never replaces the deterministic checks
                        raise Refused(f"task {tid}: no passing deterministic verification at the reviewed head")
                    verification.record(self, tid, task["head_sha"], json.loads(keep["checkpoints"]),
                                        json.loads(keep["commands"]),
                                        [{"id": i} for i in json.loads(keep["run_ids"])], "PASSED")
                    move(self.store, tid, "VERIFIED", note=f"reviewed by {agent}")
                else:
                    self._record_failure(tid, "review rejected: " + "; ".join(map(str, body.get("findings", []))))
            else:
                if task["state"] == "CLAIMED":
                    move(self.store, tid, "RUNNING", agent, "agent")
                if body["status"] == "blocked":
                    move(self.store, tid, "BLOCKED", note="; ".join(map(str, body["blockers"])) or "blocked")
                elif body["status"] == "continue":
                    count = (self.store.get_meta(f"continuations:{tid}") or 0) + 1
                    self.store.set_meta(f"continuations:{tid}", count)
                    limit = self.project.limits.get("max_continuations", 5)
                    if count > limit:
                        move(self.store, tid, "BLOCKED", note=f"continuation limit ({limit}) reached; split the task")
                    else:
                        move(self.store, tid, "READY", agent, "agent",
                             note=f"continuation {count}/{limit} from {body['head_sha'][:12]}: "
                                  f"{body['recovery_instructions'][:1500]}")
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
        wrong = [k for k, t in HANDOFF_FIELDS.items()
                 if not isinstance(body[k], t) or (t is int and isinstance(body[k], bool))]
        if wrong:
            raise Refused(f"handoff field(s) have the wrong type: {', '.join(wrong)}")
        for k in [f for f, t in HANDOFF_FIELDS.items() if t is list]:
            if not all(isinstance(x, (str, int)) and not isinstance(x, bool) for x in body[k]):
                raise Refused(f"handoff field {k} must be a list of strings")
        if body["schema_version"] != 1:
            raise Refused("unsupported handoff schema_version")
        if body["project_id"] != self.project.id:
            raise Refused("handoff belongs to a different project")
        tid = body["task_id"]
        task = self.task(tid)
        claim = self._claim_for(tid, body["agent_id"], body["assignment_generation"] or -1)
        if claim["status"] == "stale":
            raise Refused("this assignment expired; renew the claim before publishing")
        if body["session_id"] != claim["session_id"]:
            raise Refused("session_id differs from the assignment (a different or stale session)")
        if body["phase_id"] != task["phase"]:
            raise Refused("phase_id differs from the task's phase")
        if os.path.normcase(os.path.realpath(body["worktree"])) != os.path.normcase(os.path.realpath(claim["worktree"])):
            raise Refused("worktree differs from the assigned worktree")
        if body["repository"] != claim["repository"] or body["branch"] != claim["branch"]:
            raise Refused("repository or branch differs from the assignment")
        work = claim["worktree"]
        review = claim["role"] == "reviewer" or task["spec"]["type"] == "REVIEW"
        allowed_status = ("review_complete",) if review else ("awaiting_verification", "blocked", "continue")
        if body["status"] not in allowed_status:
            raise Refused(f"status must be one of {allowed_status}")
        if review and body.get("verdict") not in ("approve", "reject"):
            raise Refused("review handoff needs verdict 'approve' or 'reject'")
        if review and not (isinstance(body.get("findings", []), list) and
                           all(isinstance(f, str) for f in body.get("findings", []))):
            raise Refused("review findings must be a list of strings")
        if claim["role"] == "reviewer" and body["verdict"] == "approve":
            prior = verification.latest(self, tid)
            if not (prior and prior["verdict"] == "PASSED" and prior["head_sha"] == task["head_sha"]):
                raise Refused(f"task {tid}: no passing deterministic verification at the reviewed head")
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
            outside = [f for f in actual if not any(path_match(f, g, fold=CASE_INSENSITIVE_FS) for g in scope)]
            if outside:
                raise Refused(f"files outside the assigned scope: {', '.join(outside)}")
            if body["status"] in ("awaiting_verification", "continue") and not review and not actual:
                raise Refused("no changes were committed")
            if body["status"] == "continue":
                # Substantive progress (spec section 18/AC-24): new commits since the last checkpoint, and a
                # written next step, are required to earn a continuation instead of a failed attempt.
                prev = self.store.one("SELECT body FROM handoffs WHERE task_id=? AND accepted=1 ORDER BY id DESC "
                                      "LIMIT 1", tid)
                if prev and json.loads(prev["body"]).get("head_sha") == head:
                    raise Refused("no new commits since the last continuation checkpoint")
                if not body["recovery_instructions"].strip():
                    raise Refused("a continuation needs recovery_instructions describing the next step")
        validator = verification.EvidenceValidator(self)
        for ev in body.get("evidence_ids", []):
            digits = str(ev).replace("run-", "").lstrip("0") or "0"
            run = self.store.one("SELECT * FROM runs WHERE id=?", int(digits)) if digits.isdigit() else None
            if not run or run["task_id"] != tid:
                raise Refused(f"evidence {ev} does not exist for this task")
            problems = validator.problems(run, tid, {claim["repository"]: head}, require_clean=False)
            if problems:
                raise Refused(f"evidence {ev} is not valid at head_sha: {'; '.join(problems)}")
        return claim

    # ---------- verification and acceptance ----------

    def checkpoints_for(self, tid, create=True):
        """Worktrees a task's checks run against (several repositories for cross-repo integration)."""
        task = self.task(tid)
        spec = task["spec"]
        trees = {spec["repository"]: Path(task["worktree"])}
        for repo in spec["repositories"]:
            if repo in trees:
                continue
            source = self.project.repo_path(repo)
            path = Path(task["worktree"] + f"@{repo}")
            key = f"integration_head:{tid}@{repo}"
            if (path / ".git").exists():  # D9: harness-owned; any commit it did not make is foreign
                recorded = self.store.get_meta(key)
                if recorded is None or gitops.rev(path) != recorded:
                    detail = (f"integration worktree {path} is at {gitops.rev(path)[:12]}, not where the harness "
                              f"left it ({str(recorded)[:12]}); kept untouched for inspection")
                    self.quarantine(tid, "worktree", detail)
                    raise gitops.WorktreeQuarantined(detail)
            if not create:
                if not (path / ".git").exists():
                    raise HarnessError(f"integration worktree for {repo} is missing")
                trees[repo] = path
                continue
            recorded = self.store.get_meta(key)
            gitops.ensure_worktree(source, path, f"harness/{self.project.id}/{tid}@{repo}",
                                   gitops.rev(source, self.project.repos[repo]["baseline"]),
                                   expected_heads={recorded} if recorded else None, fresh_only=recorded is None,
                                   exact=True)
            for dep, dep_repo, head in self.predecessors(tid):
                if dep_repo == repo:
                    conflicts = gitops.merge_into(path, head)
                    if conflicts:
                        raise HarnessError(f"merge conflict with {dep} in {repo}: {', '.join(conflicts)}")
            self.store.set_meta(key, gitops.rev(path))
            trees[repo] = path
        return trees

    @contextmanager
    def reserve(self, command_ids, tid=None, wait=None):
        """Hold every named resource the commands declare (database, port, device...) for as long as they run,
        across threads and processes. Busy resources are waited for, then refused as ResourceBusy (a deferral,
        never a task failure). Reservations of dead holders are discarded."""
        names = sorted({r for c in command_ids if c in self.project.commands
                        for r in self.project.commands[c]["resources"]})
        if not names:
            yield []
            return
        wait = self.project.limits.get("resource_wait_seconds", 600) if wait is None else wait
        deadline, token = time.monotonic() + wait, uuid.uuid4().hex
        marks = ",".join("?" * len(names))
        while True:
            with self.store.tx() as c:
                busy = []
                for r in c.execute(f"SELECT * FROM resource_reservations WHERE name IN ({marks})", names).fetchall():
                    if not identity_alive(r["pid"], r["pid_start"]):
                        c.execute("DELETE FROM resource_reservations WHERE name=? AND token=?", (r["name"], r["token"]))
                        continue
                    busy.append(f"{r['name']} (task {r['task_id']})")
                for r in c.execute(f"SELECT l.name, c.task_id FROM locks l JOIN claims c ON c.id=l.claim_id WHERE "
                                   f"l.kind='resource' AND c.status IN ('active','stale') AND l.name IN ({marks})",
                                   names).fetchall():
                    if r["task_id"] != tid:
                        busy.append(f"{r['name']} (claimed by task {r['task_id']})")
                if not busy:
                    for n in names:
                        c.execute("INSERT INTO resource_reservations VALUES(?,?,?,?,?,?)",
                                  (n, token, tid, os.getpid(), process_start(os.getpid()), iso()))
                    break
            if time.monotonic() >= deadline:
                raise ResourceBusy(f"resource(s) in use: {', '.join(sorted(set(busy)))}")
            time.sleep(0.05)
        try:
            yield names
        finally:
            with self.store.tx() as c:
                c.execute("DELETE FROM resource_reservations WHERE token=?", (token,))

    def run_checks(self, command_ids, worktrees, task_id=None, exact=False, reuse=True, checkout="other"):
        with self.reserve(command_ids, task_id):
            return self._run_checks(command_ids, worktrees, task_id, exact, reuse, checkout)

    def _run_checks(self, command_ids, worktrees, task_id=None, exact=False, reuse=True, checkout="other"):
        results = []
        for cid in command_ids:
            command = self.project.commands[cid]
            try:
                r = self.executor.run(cid, worktrees, task_id, exact=exact, reuse=reuse, checkout=checkout)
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
        """Run the task's mandatory checks against its exact candidate and decide the next state.

        The candidate is snapshotted before the checks and compared again afterwards (COR-01): if any
        repository HEAD moved, a tree became dirty, or the trusted configuration changed while the checks
        ran, the result is discarded and the task waits for a fresh verification."""
        self.require_trust()
        with self.store.tx():
            task = self.task(tid)
            if task["state"] != "AWAITING_VERIFICATION" or self.live_claim(tid):
                raise Refused(f"task {tid} is not waiting for verification")
            if task["spec"]["review"] and task["checks_passed"]:
                raise Refused(f"task {tid} is waiting for an independent review")
            if self.orphaned(tid):
                raise Refused(f"task {tid}: an earlier check process is still running (orphaned); "
                              "stop it before verifying again")
            move(self.store, tid, "VERIFYING")
            self.store.set_meta(f"verifier:{tid}", {"pid": os.getpid(), "start": process_start(os.getpid())})
        spec = task["spec"]
        trust_before = self.project.trust_hash()
        try:
            trees = self.checkpoints_for(tid)
            before, dirty = verification.snapshot(trees)
            if before[spec["repository"]] != task["head_sha"]:
                raise HarnessError(f"worktree moved to {before[spec['repository']][:12]} after the handoff")
            if dirty:
                raise HarnessError(f"candidate has uncommitted changes: {dirty}")
            # Checks run in fresh, harness-owned checkouts of exactly these commits: nothing an agent left in
            # its worktree (ignored files, index flags, untracked data) is visible to them.
            vroot = self.project.root.parent / f"{self.project.root.name}.worktrees" / self.project.id / "_verify" / tid
            vtrees = {repo: gitops.verification_checkout(self.project.repo_path(repo), head, vroot / repo)
                      for repo, head in before.items()}
            problems, contract_state = contracts.check(self.project, vtrees)
            if problems:
                raise HarnessError("contract incompatibility: " + "; ".join(problems))
            commands = self.required_checks(tid, spec, vtrees)
            started = __import__("time").monotonic()
            decisions = incremental.plan(self, commands, vtrees, exact=spec["tier"] >= 4)["decisions"]
            results = self.run_checks(commands, vtrees, tid, exact=spec["tier"] >= 4, checkout="verification")
            self.last_metrics = incremental.measure(self, tid, commands, results, started, decisions)
            after, dirty_after = verification.snapshot(trees)
            vafter, _ = verification.snapshot(vtrees)
            if vafter != before:
                after = {r: (vafter[r] if vafter[r] != before[r] else after.get(r)) for r in before}
        except ResourceBusy as e:  # contention is a deferral, not a failure (QA03-F02)
            move(self.store, tid, "AWAITING_VERIFICATION", note=f"deferred: {e}")
            self.store.set_meta(f"deferred:{tid}", str(e))
            return "DEFERRED"
        except HarnessError as e:
            move(self.store, tid, "BLOCKED", note=str(e))
            return "BLOCKED"
        moved = [r for r in before if after.get(r) != before[r]]
        stale = [r for r in results if r.get("id") and any(
            (r.get("applied_to") or json.loads(r["checkpoints"])).get(repo) != sha_ for repo, sha_ in before.items()
            if repo in (r.get("applied_to") or json.loads(r["checkpoints"])))]
        if moved or dirty_after or stale or self.project.trust_hash() != trust_before:
            why = (f"moved: {moved}" if moved else "") + (f" dirty: {dirty_after}" if dirty_after else "") + \
                  (" evidence for another checkpoint" if stale else "") + \
                  (" configuration changed" if self.project.trust_hash() != trust_before else "")
            self.store.event("verification_discarded", task_id=tid, reason=why.strip())
            move(self.store, tid, "AWAITING_VERIFICATION", note=f"candidate changed during verification "
                 f"({why.strip()}); result discarded, will re-verify")
            if moved or dirty_after:
                move(self.store, tid, "BLOCKED", note=f"candidate changed during verification ({why.strip()}); "
                     "a person must decide which commit is the candidate")
            return "STALE"
        verdict = aggregate(results) if commands else "EMPTY"
        passed = verdict == "PASSED" or (verdict == "EMPTY" and (spec["review"] or spec["type"] == "REVIEW"))
        verification.record(self, tid, task["head_sha"], before, commands, results,
                            "PASSED" if passed else verdict)
        if passed:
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
        """Entry point after verification; every completion goes through finalize()."""
        return self.finalize(tid)

    def acceptance(self, tid):
        """The one authoritative acceptance predicate (IM.01; QA01-01, QA01-02, QA02-F4).

        Returns (verdict, detail) with verdict one of:
          accept    -- every gate holds now
          reverify  -- the exact checkpoint or its evidence no longer validates (detail: problems)
          hosted    -- required hosted checks are not green for the exact SHA now (detail: reasons)
          approval  -- these operations are not currently authorized (detail: operations)
          denied    -- the latest decision for an operation at this checkpoint is a denial
          untrusted -- the configuration is not owner-signed
        Approvals are re-evaluated through authorized() on every call, so expiry, denial, scope and the exact
        checkpoint apply to every completion path, including after the final owner decision."""
        task = self.task(tid)
        spec = task["spec"]
        head = task["head_sha"] or ""
        if not self.trusted():
            return "untrusted", ["the configuration is not signed by the owner"]
        human = spec["type"] == "HUMAN"
        gates = ["human-action"] if human else list(spec["approvals"])
        if not human and head:
            problems = verification.revalidate(self, tid)
            if problems:
                return "reverify", problems
            if task["base_sha"] and spec["type"] != "SCRIPT":
                touched = verification.protected_changes(
                    self, gitops.changed_files(task["worktree"], task["base_sha"], head))
                if touched:
                    gates.append("protected-change")
        # Decisions raised dynamically for this checkpoint (requires_human, protected-change, ...) count too.
        for row in self.store.all("SELECT DISTINCT operation FROM approvals WHERE task_id=? AND checkpoint=?",
                                  tid, head):
            if row["operation"] not in gates:
                gates.append(row["operation"])
        if not human and head and hosted_ci.needs_gate(self, spec):
            result = hosted_ci.gate(self, head, spec["repository"], tid)
            if result["verdict"] != hosted_ci.ELIGIBLE:
                return "hosted", result["reasons"] or ["hosted gate not eligible"]
        missing = []
        for op in gates:
            if self.authorized(op, tid, head):
                continue
            latest = self.store.one("SELECT status FROM approvals WHERE task_id=? AND operation=? AND checkpoint=? "
                                    "ORDER BY id DESC LIMIT 1", tid, op, head)
            if latest and latest["status"] == "denied":
                return "denied", [op]
            missing.append(op)
        return ("approval", missing) if missing else ("accept", [])

    def finalize(self, tid):
        """Apply the acceptance predicate to a VERIFIED, AWAITING_APPROVAL or ACCEPTED task."""
        task = self.task(tid)
        state = task["state"]
        if state not in ("VERIFIED", "AWAITING_APPROVAL", "ACCEPTED"):
            return state
        spec = task["spec"]
        if (spec["tier"] >= 4 or spec.get("release")) and not self.project.ci.get("required_hosted_checks") \
                and spec["type"] != "HUMAN":
            self.store.event("release_gate_not_configured", task_id=tid,
                             note="accepted on local checks only: ci.required_hosted_checks is empty")
        verdict, detail = self.acceptance(tid)
        actor = "owner" if state == "AWAITING_APPROVAL" else "orchestrator"
        with self.store.tx() as c:
            task = self.task(tid)
            if task["state"] != state:
                return task["state"]
            head = task["head_sha"] or ""
            if verdict == "accept":
                if state != "ACCEPTED":
                    move(self.store, tid, "ACCEPTED", actor, actor)
                move(self.store, tid, "COMPLETED")
            elif state == "ACCEPTED":  # legacy/crash state: cannot move back; say why it is held
                c.execute("UPDATE tasks SET note=?,updated=? WHERE id=?",
                          (f"held: {verdict}: " + "; ".join(map(str, detail))[:1500], iso(), tid))
                self.store.event("acceptance_held", task_id=tid, verdict=verdict, detail=list(map(str, detail))[:20])
            elif verdict == "reverify":
                move(self.store, tid, "AWAITING_VERIFICATION", checks_passed=0,
                     note="re-verification needed: " + "; ".join(detail)[:3000])
                self.store.event("acceptance_revalidation_failed", task_id=tid, problems=detail[:20])
            elif verdict == "denied":
                move(self.store, tid, "BLOCKED", note=f"{detail[0]} was denied for this checkpoint")
            elif verdict == "approval":
                for op in detail:
                    reason = f"task {tid}: {spec['title']}"
                    if op == "protected-change":
                        reason = f"task {tid} changes protected verification files; review them before acceptance"
                    self.request_approval(tid, op, reason)
                note = f"needs approval: {', '.join(detail)}"
                if state == "VERIFIED":
                    move(self.store, tid, "AWAITING_APPROVAL", note=note)
                elif task["note"] != note:
                    c.execute("UPDATE tasks SET note=?,updated=? WHERE id=?", (note, iso(), tid))
            else:  # hosted / untrusted: stay where we are and say why
                note = (f"waiting for required hosted checks on {head[:12]}: " if verdict == "hosted" else
                        "waiting: ") + "; ".join(map(str, detail))[:1500]
                if verdict == "hosted":
                    note += (f". The owner pushes the branch {task['branch']} at {head[:12]}; nothing is pushed by "
                             "the harness.")
                if task["note"] != note:
                    c.execute("UPDATE tasks SET note=?,updated=? WHERE id=?", (note, iso(), tid))
        return self.task(tid)["state"]

    # ---------- approvals ----------

    def authorized(self, operation, target, checkpoint=""):
        """True only for a preauthorization inside the owner-signed configuration, or an approval row whose
        owner signature covers exactly this operation, target and checkpoint and has not expired."""
        if self.trusted():
            for p in self.project.preauthorized:
                if p.get("operation") == operation and fnmatchcase(target, p.get("target", "")) \
                        and (not p.get("checkpoint") or p["checkpoint"] == checkpoint) \
                        and (not p.get("expires_at") or p["expires_at"] > iso()):
                    return True
        for row in self.store.all("SELECT * FROM approvals WHERE status='approved' AND operation=? AND target=? "
                                  "AND checkpoint=?", operation, target, checkpoint):
            if row["expires_at"] and row["expires_at"] <= iso():
                continue
            if self._approval_valid(row):
                return True
        return False

    def _approval_valid(self, row):
        try:
            payload = json.loads(row["payload"] or "null")
        except ValueError:
            return False
        if not isinstance(payload, dict):
            return False
        expected = authz.approval_payload(self.project.id, row, row["status"], row["expires_at"],
                                          self.project.trust_hash())
        return payload == expected and self.owner.verify(payload, row["signature"] or "")

    def request_approval(self, tid, operation, reason, scope="task", restrictions="", requested_by="orchestrator"):
        with self.store.tx() as c:
            task = self.task(tid)
            checkpoint = task["head_sha"] or ""
            existing = c.execute("SELECT id FROM approvals WHERE status='pending' AND operation=? AND target=? "
                                 "AND checkpoint=?", (operation, tid, checkpoint)).fetchone()
            if existing:
                return existing["id"]
            from .executor import known_secrets, redact
            reason = redact(reason, known_secrets())
            aid = c.execute("INSERT INTO approvals(task_id,operation,scope,target,checkpoint,reason,restrictions,"
                            "status,requested,requested_by) VALUES(?,?,?,?,?,?,?,'pending',?,?)",
                            (tid, operation, scope, tid, checkpoint, reason[:2000], restrictions, iso(),
                             requested_by)).lastrowid
            self.store.event("approval_requested", task_id=tid, approval=aid, operation=operation)
            return aid

    def decide(self, approval_id, approve, signer, expires_in=None):
        """Owner only: the decision is signed with the owner key over its exact scope and checkpoint."""
        self._refuse_agent("decide approvals")
        authz.require_signer(signer, "decide approvals")
        if self.owner.fingerprint() and signer.fingerprint != self.owner.fingerprint():
            raise Refused("the unlocked key is not this project's owner key")
        with self.store.tx() as c:
            a = self.store.one("SELECT * FROM approvals WHERE id=?", approval_id)
            if not a or a["status"] != "pending":
                raise Refused(f"approval {approval_id} is not pending")
            status = "approved" if approve else "denied"
            expires = later(expires_in) if expires_in else None
            payload = authz.approval_payload(self.project.id, a, status, expires, self.project.trust_hash())
            c.execute("UPDATE approvals SET status=?,approver=?,decided=?,expires_at=?,payload=?,signature=? "
                      "WHERE id=?", (status, signer.fingerprint, iso(), expires, canonical(payload),
                                     signer.sign(payload), approval_id))
            self.store.event("approval_decided", "owner", a["task_id"], approval=approval_id, approve=approve,
                             fingerprint=signer.fingerprint)
            task = self.task(a["task_id"]) if a["task_id"] else None
            if not task or task["state"] != "AWAITING_APPROVAL":
                return
            if not approve:
                move(self.store, a["task_id"], "BLOCKED", note=f"{a['operation']} denied by the owner")
                return
            left = self.store.one("SELECT COUNT(*) n FROM approvals WHERE task_id=? AND status='pending'",
                                  a["task_id"])["n"]
        if not left:
            self._finish_approved(a["task_id"])
        self.promote()

    def _finish_approved(self, tid):
        """All pending decisions are in: the same acceptance predicate decides (no separate path)."""
        self.finalize(tid)

    def retry(self, tid, signer):
        """Owner only: reset a blocked or failed task's retry budget."""
        self._refuse_agent("reset a task's retry limit")
        authz.require_signer(signer, "reset a task's retry limit")
        self.store.event("owner_retry", "owner", tid, fingerprint=signer.fingerprint,
                         proof=signer.sign({"kind": "retry", "project": self.project.id, "task": tid,
                                            "at": iso()}))
        move(self.store, tid, "READY", "owner", "owner", note=self.task(tid)["note"], attempts=0)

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


def _safe_canonical(body):
    try:
        return canonical(redact_obj(body))
    except (RecursionError, TypeError, ValueError):
        return '"<handoff could not be stored: malformed>"'


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0
