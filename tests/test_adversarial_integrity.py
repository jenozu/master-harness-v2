"""Adversarial regressions for COR-01, COR-03, COR-04, COR-05, COR-07, COR-08, COR-09, COR-10."""
import json
import sqlite3
from pathlib import Path

from support import CHECK, OWNER, Case, agent, command, gitops, init_repo

from harness import ci, verification
from harness.db import MIGRATIONS, Store, check_database, restore
from harness.state import move
from harness.util import ConfigError, HarnessError, Refused

SNEAK = """import pathlib, subprocess
pathlib.Path("sneaky.txt").write_text("x")
subprocess.run(["git", "add", "sneaky.txt"], check=True)
subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", "-c", "commit.gpgsign=false", "commit", "-qm",
                "sneak"], check=True)
"""


def commit(work, files, message="change"):
    for name, text in files.items():
        (Path(work) / name).parent.mkdir(parents=True, exist_ok=True)
        (Path(work) / name).write_text(text, encoding="utf-8", newline="\n")
    gitops.git(work, "add", "--", *files)
    gitops.git(work, *gitops.IDENTITY, "commit", "-qm", message)


class ExactCheckpoint(Case):
    """COR-01: evidence and acceptance are bound to one exact commit."""

    def test_a_commit_made_while_checks_run_discards_the_result(self):
        h = self.project([agent("A", ["a.txt"], ["sneak"])], {"sneak": {"argv": ["{python}", "sneak.py"]}},
                         files={"sneak.py": SNEAK})
        self.implement(h, "A", "agent-1", {"a.txt": "a\n"})
        self.assertEqual(h.verify("A"), "STALE")
        self.assertEqual(h.states()["A"], "BLOCKED")
        self.assertFalse(h.store.one("SELECT 1 x FROM verifications WHERE task_id='A'"))
        self.assertTrue(h.store.one("SELECT 1 x FROM events WHERE kind='verification_discarded'"))

    def test_moving_head_after_verification_blocks_acceptance(self):
        h = self.project([agent("A", ["a.txt"], ["a"], approvals=["publish"])], {"a": command("a.txt")})
        self.schedule(h)
        self.assertEqual(h.states()["A"], "AWAITING_APPROVAL")
        commit(h.task("A")["worktree"], {"a.txt": "BUG\n"}, "after verification")
        h.decide(h.store.one("SELECT id FROM approvals WHERE status='pending'")["id"], True, OWNER)
        self.assertEqual(h.states()["A"], "AWAITING_VERIFICATION")
        self.assertIn("re-verification needed", h.task("A")["note"])

    def test_stale_verified_state_on_restart_is_not_accepted(self):
        h = self.project([agent("A", ["a.txt"], ["a"], approvals=["publish"])], {"a": command("a.txt")})
        self.schedule(h)
        commit(h.task("A")["worktree"], {"a.txt": "changed\n"}, "moved")
        with h.store.tx() as c:  # crash between transactions leaves the task VERIFIED
            c.execute("UPDATE tasks SET state='VERIFIED' WHERE id='A'")
        h.reconcile()
        self.assertEqual(h.states()["A"], "AWAITING_VERIFICATION")

    def test_dirty_candidate_is_never_verified(self):
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        self.implement(h, "A", "agent-1", {"a.txt": "a\n"})
        (Path(h.task("A")["worktree"]) / "a.txt").write_text("uncommitted\n")
        self.assertEqual(h.verify("A"), "BLOCKED")
        self.assertIn("uncommitted", h.task("A")["note"])


class Evidence(Case):
    """COR-07: corrupted, rewritten or outdated evidence is refused."""

    def test_tampered_log_is_not_reused(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["a"]}], {"a": command("README.md")})
        first = h.run_checks(["a"], {"main": self.root}, checkout="verification")[0]
        self.assertTrue(h.run_checks(["a"], {"main": self.root}, checkout="verification")[0]["reused"])
        (h.project.dir / first["record"]["stdout"]["path"]).write_text("forged\n")
        second = h.run_checks(["a"], {"main": self.root}, checkout="verification")[0]
        self.assertFalse(second["reused"])
        self.assertNotEqual(second["id"], first["id"])

    def test_a_rewritten_run_row_invalidates_acceptance(self):
        h = self.project([agent("A", ["a.txt"], ["a"], approvals=["publish"])], {"a": command("a.txt")})
        self.schedule(h)
        rid = json.loads(verification.latest(h, "A")["run_ids"])[0]
        with h.store.tx() as c:  # an attacker drops the immutability trigger and edits the record
            c.execute("DROP TRIGGER runs_no_rewrite")
            record = json.loads(c.execute("SELECT record FROM runs WHERE id=?", (rid,)).fetchone()[0])
            record["reason"] = "edited"
            c.execute("UPDATE runs SET exit_code=0, record=? WHERE id=?", (json.dumps(record), rid))
        problems = verification.revalidate(h, "A")
        self.assertTrue(any("digest" in p for p in problems), problems)
        h.decide(h.store.one("SELECT id FROM approvals WHERE status='pending'")["id"], True, OWNER)
        self.assertEqual(h.states()["A"], "AWAITING_VERIFICATION")

    def test_evidence_from_another_commit_or_failed_run_is_refused_in_a_handoff(self):
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        claim = h.claim("A", "agent-1")
        work = Path(claim["worktree"])
        commit(work, {"a.txt": "BUG\n"})
        failed = h.run_checks(["a"], {"main": work}, task_id="A")[0]
        self.assertEqual(failed["status"], "FAILED")
        body = h.template("A")
        body["evidence_ids"] = [f"run-{failed['id']:06d}"]
        with self.assertRaisesRegex(Refused, "status is FAILED"):
            h.submit(body)
        commit(work, {"a.txt": "ok\n"})
        body = h.template("A")
        body["evidence_ids"] = [f"run-{failed['id']:06d}"]
        with self.assertRaisesRegex(Refused, "not valid at head_sha"):
            h.submit(body)


class Handoffs(Case):
    """COR-03: a handoff must match its live claim, session, worktree, phase, git state and types."""

    def test_mismatched_fields_are_refused_and_logged(self):
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        good = self.implement(h, "A", "agent-1", {"a.txt": "a\n"}, submit=False)
        forgeries = {"session_id": "another-session", "worktree": str(self.tmp), "phase_id": "9",
                     "assignment_generation": "1", "changed_files": "a.txt", "requires_human": "no",
                     "agent_id": "agent-2", "head_sha": good["base_sha"]}
        for field, value in forgeries.items():
            with self.subTest(field):
                with self.assertRaises(Refused):
                    h.submit({**good, field: value})
        for field in ("phase_id", "worktree", "tests_executed", "recovery_instructions"):
            with self.subTest(missing=field):
                body = dict(good)
                del body[field]
                with self.assertRaisesRegex(Refused, "lacks required"):
                    h.submit(body)
        rejected = h.store.one("SELECT COUNT(*) n FROM handoffs WHERE accepted=0")["n"]
        self.assertGreaterEqual(rejected, len(forgeries) + 4)
        h.submit(good)
        self.assertEqual(h.states()["A"], "AWAITING_VERIFICATION")

    def test_stale_worker_cannot_complete_a_reassigned_task(self):
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        old = self.implement(h, "A", "agent-old", {"a.txt": "old\n"}, submit=False)
        h.interrupt("A", "lease expired", worker_stopped=False)
        h.recover("A", confirm_stopped=True)
        h.claim("A", "agent-new")
        with self.assertRaises(Refused):
            h.submit(old)
        with self.assertRaises(Refused):
            h.submit({**old, "assignment_generation": old["assignment_generation"] + 1})
        self.assertEqual(h.task("A")["generation"], 2)


class GraphAndOwnership(Case):
    """COR-04 typed dependencies and cycles; COR-05 cross-task ownership."""

    def test_cycles_and_missing_dependencies_are_invalid(self):
        init_repo(self.root, {"check.py": CHECK})
        for tasks in ([agent("A", ["a"], ["a"], depends_on=["B"]), agent("B", ["b"], ["a"], depends_on=["A"])],
                      [agent("A", ["a"], ["a"], depends_on=["Z"])],
                      [agent("A", ["a"], ["a"], depends_on=[{"task": "A", "kind": "weird"}])]):
            self.write_config(tasks, {"a": command("README.md")})
            with self.assertRaises(ConfigError):
                self.open()

    def test_dependency_kinds_have_distinct_thresholds(self):
        h = self.project([agent("A", ["a.txt"], ["a"], approvals=["publish"]),
                          agent("V", ["v.txt"], ["a"], depends_on=[{"task": "A", "kind": "verified"}]),
                          agent("X", ["x.txt"], ["a"], depends_on=[{"task": "A", "kind": "accepted"}])],
                         {"a": command("README.md")})
        self.schedule(h)
        self.assertEqual(h.states()["A"], "AWAITING_APPROVAL")
        self.assertEqual(h.states()["V"], "COMPLETED")
        self.assertEqual(h.states()["X"], "PLANNED")

    def test_overlapping_scopes_cannot_be_claimed_together(self):
        h = self.project([agent("A", ["src/**"], ["a"]), agent("B", ["src/x/*.py"], ["a"]),
                          agent("C", ["docs/**"], ["a"])], {"a": command("README.md")})
        h.claim("A", "agent-1")
        with self.assertRaisesRegex(Refused, "held by task A"):
            h.claim("B", "agent-2")
        h.claim("C", "agent-3")
        claims = h.store.all("SELECT worktree FROM claims WHERE status='active'")
        self.assertEqual(len({c["worktree"] for c in claims}), 2, "distinct worktrees")


CONTRACT_V = '{"version": "%s"}\n'


class Contracts(Case):
    """COR-09: individually green repositories with an incompatible contract never integrate."""

    def build(self, consumer_version, match="exact"):
        init_repo(self.tmp / "api", {"contract.json": CONTRACT_V % "2.1", "check.py": CHECK})
        return self.project(
            [{"id": "INT", "phase": "1", "type": "SCRIPT", "verify": ["a"], "repositories": ["api"], "tier": 3}],
            {"a": command("README.md")},
            config={"repositories": {"main": {"path": "."}, "api": {"path": "../api"}},
                    "contracts": {"orders": {"provider": {"repository": "api", "file": "contract.json"},
                                             "consumers": {"main": "orders-version.txt"}, "match": match}}},
            files={"orders-version.txt": consumer_version + "\n"})

    def test_incompatible_contract_blocks_integration(self):
        h = self.build("1.0")
        self.schedule(h)
        self.assertEqual(h.states()["INT"], "BLOCKED")
        self.assertIn("contract incompatibility", h.task("INT")["note"])

    def test_compatible_contract_integrates(self):
        h = self.build("2.0", match="major")
        self.schedule(h)
        self.assertEqual(h.states()["INT"], "COMPLETED")


class Migrations(Case):
    """COR-08: forward migration, rollback on failure, validated backup and restore."""

    def v1(self):
        path = self.tmp / "state.db"
        s = Store(path, migrations=MIGRATIONS[:1])
        with s.tx() as c:
            c.execute("INSERT INTO tasks(id,phase,spec,spec_hash,state,updated) VALUES('T','1','{}','x','READY','t')")
        s.event("created", task_id="T")
        s.close()
        return path

    def test_v1_upgrades_with_backup_and_keeps_data(self):
        path = self.v1()
        s = Store(path)
        self.assertEqual(s.version(), len(MIGRATIONS))
        self.assertEqual(s.one("SELECT state FROM tasks WHERE id='T'")["state"], "READY")
        self.assertEqual(s.integrity(), [])
        self.assertEqual(s.foreign_key_problems(), [])
        self.assertTrue(list(self.tmp.glob("state.db.v1.*.bak")))
        s.close()
        Store(path).close()  # idempotent

    def test_a_failing_migration_rolls_back(self):
        path = self.v1()
        broken = MIGRATIONS[:1] + ["CREATE TABLE half_done(a); INSERT INTO no_such_table VALUES(1);"]
        with self.assertRaisesRegex(HarnessError, "rolled back"):
            Store(path, migrations=broken)
        probe = sqlite3.connect(path)
        self.assertEqual(probe.execute("PRAGMA user_version").fetchone()[0], 1)
        self.assertIsNone(probe.execute("SELECT name FROM sqlite_master WHERE name='half_done'").fetchone())
        probe.close()

    def test_restore_validates_the_backup(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["a"]}], {"a": command("README.md")})
        good = h.store.backup(self.tmp / "good.db")
        self.schedule(h)
        self.assertEqual(h.states()["S"], "COMPLETED")
        bad = self.tmp / "bad.db"
        bad.write_bytes(b"not a database" * 100)
        self.assertTrue(check_database(bad))
        with self.assertRaises(HarnessError):
            restore(h.store, bad)
        restore(h.store, good)
        self.assertEqual(h.states()["S"], "READY")


class ReleasePlan(Case):
    """COR-10: a narrow last-commit plan cannot certify a whole branch."""

    def test_release_plan_is_cumulative_from_the_baseline(self):
        init_repo(self.root, {"check.py": CHECK, "README.md": "x\n", "src/a.py": "1\n"})
        baseline = gitops.rev(self.root)
        self.write_config([], {"src": command("README.md"), "docs": command("README.md", mandatory=False)},
                          config={"repositories": {"main": {"path": ".", "baseline": baseline}},
                                  "components": {"core": {"paths": ["src/**"], "checks": ["src"]}},
                                  "ci": {"docs_checks": ["docs"]}})
        h = self.open()
        h.trust(OWNER)
        commit(self.root, {"src/a.py": "2\n"}, "big change")
        prev = gitops.rev(self.root)
        commit(self.root, {"NOTES.md": "doc\n"}, "docs fix")
        narrow = ci.plan(h.project, h.store, prev)
        self.assertEqual([c["command"] for c in narrow["checks"]], ["docs"])
        self.assertFalse(narrow["certifies_release"])
        self.assertIn("src", narrow["omitted_reasons"])
        full = ci.plan(h.project, h.store, prev, release=True)
        self.assertEqual(full["base"], baseline)
        self.assertEqual(full["tier"], 4)
        self.assertIn("src", [c["command"] for c in full["checks"]])
        self.assertTrue(full["certifies_release"])
