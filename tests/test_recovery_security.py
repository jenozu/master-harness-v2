import os
import subprocess
import sys
import time
from pathlib import Path

from support import OWNER, INTRUDER, Case, agent, command, gitops

from harness.util import Refused, inside

CRASH = """import os, sys, threading, time
sys.path.insert(0, sys.argv[1])
from harness.core import Harness
from harness.scheduler import Scheduler
h = Harness(sys.argv[2])
def die():
    while True:
        time.sleep(0.1)
        if (h.project.root / "started").exists():
            os._exit(9)
        h.store.close()
threading.Thread(target=die, daemon=True).start()
Scheduler(h, {}, log=lambda *a: None).run()
"""
SLOW = """import pathlib, sys, time
marker = pathlib.Path(sys.argv[1])
if not marker.exists():
    marker.write_text("x")
    time.sleep(8)
"""


class Recovery(Case):
    def test_crash_mid_execution_resumes_without_false_pass_or_duplicates(self):
        marker = self.tmp / "app" / "started"
        h = self.project(
            [{"id": "S1", "phase": "1", "type": "SCRIPT", "verify": ["quick"]},
             {"id": "S2", "phase": "1", "type": "SCRIPT", "verify": ["slow"], "depends_on": ["S1"]}],
            {"quick": command("README.md"), "slow": {"argv": ["{python}", "slow.py", str(marker)]}},
            files={"slow.py": SLOW, ".gitignore": ".harness/\nstarted\n"})
        script = self.tmp / "crash.py"
        script.write_text(CRASH, encoding="utf-8")
        repo = str(Path(__file__).resolve().parent.parent)
        # no pipes: the orphaned grandchild would hold them open after the crash
        code = subprocess.run([sys.executable, str(script), repo, str(self.root)], timeout=60,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
        self.assertEqual(code, 9)
        h = self.open()
        self.assertEqual(h.states()["S1"], "COMPLETED", "committed work survives")
        self.assertNotEqual(h.states()["S2"], "COMPLETED")
        first = h.reconcile()
        slow = h.store.one("SELECT * FROM runs WHERE command_id='slow'")
        if slow["status"] == "RUNNING":
            # COR-11: the command's own process group outlived the crashed scheduler. It is reported as an
            # orphan and never marked finished (or passed) while it may still have side effects.
            self.assertEqual([o["run"] for o in first["orphaned_runs"]], [slow["id"]])
            deadline = time.monotonic() + 30
            while h.store.one("SELECT status FROM runs WHERE id=?", slow["id"])["status"] == "RUNNING":
                self.assertLess(time.monotonic(), deadline, "orphan never ended")
                time.sleep(0.5)
                h.reconcile()
        rows = h.store.all("SELECT command_id,status FROM runs ORDER BY id")
        self.assertEqual([(r["command_id"], r["status"]) for r in rows],
                         [("quick", "PASSED"), ("slow", "INTERRUPTED")])
        summary, _ = self.schedule(h)
        self.assertEqual(summary["outcome"], "complete")
        self.schedule(h)
        self.assertEqual(h.store.one("SELECT COUNT(*) n FROM runs WHERE command_id='quick'")["n"], 1)
        self.assertEqual(h.store.one("SELECT COUNT(*) n FROM runs WHERE command_id='slow'")["n"], 2)

    def test_usage_limit_preserves_work_and_a_replacement_resumes(self):
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        summary, mock = self.schedule(h, {"A": [{"outcome": "usage_limit", "writes": {"a.txt": "partial\n"}}]})
        self.assertEqual(h.states()["A"], "READY")
        self.assertEqual(summary["outcome"], "blocked")
        worktree = Path(h.task("A")["worktree"])
        self.assertEqual((worktree / "a.txt").read_text(), "partial\n")
        # A different provider picks up the same assignment through the manual route.
        self.schedule(h, manual_only=True)
        claim = h.live_claim("A")
        self.assertEqual((claim["agent_id"].split("-")[0], claim["generation"]), ("manual", 2))
        packet = next((h.project.dir / "packets").glob("A-g2.md")).read_text()
        self.assertIn("usage limit", packet)
        self.implement(h, "A", claim["agent_id"], {"a.txt": "finished\n"})
        self.assertEqual(h.verify("A"), "PASSED")

    def test_handoff_written_to_worktree_outbox_is_collected_on_restart(self):
        import json
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        self.schedule(h, manual_only=True)
        claim = h.live_claim("A")
        body = self.implement(h, "A", claim["agent_id"], {"a.txt": "x\n"}, submit=False)
        outbox = Path(claim["worktree"]) / ".harness"
        outbox.mkdir(exist_ok=True)
        (outbox / "outbox.json").write_text(json.dumps(body))
        summary, _ = self.schedule(self.open(), manual_only=True)
        self.assertEqual(summary["outcome"], "complete")

    def test_export_and_backup(self):
        from harness import report
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("README.md")})
        self.schedule(h)
        data = report.export(h)
        self.assertFalse(data["authoritative"])
        backup = h.store.backup(self.tmp / "backup.db")
        self.assertTrue(backup.stat().st_size > 0)
        with self.assertRaises(Refused):
            report.restore(h, data)
        fresh = self.fresh_state()
        report.restore(fresh, data)
        self.assertEqual(fresh.states()["A"], "READY",
                         "an export is never trusted as proof of acceptance")

    def fresh_state(self):
        import shutil
        other = self.tmp / "restored"
        shutil.copytree(self.root, other, ignore=shutil.ignore_patterns("state.db*", "runs"))
        self.root = other
        h = self.open()
        h.trust(OWNER)
        return h


class Security(Case):
    def test_repository_hooks_are_not_run_by_the_harness(self):
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("README.md")})
        marker = self.tmp / "hook-ran"
        hook = self.root / ".git" / "hooks" / "post-checkout"
        hook.write_text(f"#!/bin/sh\necho x > '{marker.as_posix()}'\n", newline="\n")
        hook.chmod(0o755)
        h.claim("A", "one")
        self.assertFalse(marker.exists())

    def test_out_of_scope_dirty_or_forged_handoffs_rejected(self):
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        claim = h.claim("A", "one")
        h.renew("A", "one")
        work = Path(claim["worktree"])

        def commit(name):
            (work / name).write_text("x\n")
            gitops.git(work, "add", "--", name)
            gitops.git(work, *gitops.IDENTITY, "commit", "-qm", name)

        commit("a.txt")
        (work / "scratch.txt").write_text("uncommitted")
        with self.assertRaisesRegex(Refused, "uncommitted"):
            h.submit(h.template("A"))
        self.assertTrue((work / "scratch.txt").exists())
        (work / "scratch.txt").unlink()
        for change, message in [({"project_id": "other"}, "different project"),
                                ({"changed_files": []}, "does not match git"),
                                ({"assignment_generation": 9}, "stale or released"),
                                ({"head_sha": claim["base_sha"]}, "current tip"),
                                ({"base_sha": "0" * 40}, "not a commit"),
                                ({"evidence_ids": ["run-999"]}, "evidence")]:
            with self.subTest(message), self.assertRaisesRegex(Refused, message):
                h.submit({**h.template("A"), **change})
        commit("README.md")
        with self.assertRaisesRegex(Refused, "outside the assigned scope: README.md"):
            h.submit(h.template("A"))

    def test_rename_out_of_scope_is_detected(self):
        h = self.project([agent("A", ["new/**"], ["a"])], {"a": command("README.md")})
        claim = h.claim("A", "one")
        work = Path(claim["worktree"])
        (work / "new").mkdir()
        gitops.git(work, "mv", "README.md", "new/README.md")
        gitops.git(work, *gitops.IDENTITY, "commit", "-qm", "move")
        with self.assertRaisesRegex(Refused, "outside the assigned scope: README.md"):
            h.submit(h.template("A"))

    def test_path_traversal_and_links_rejected(self):
        for bad in ("../x", "a/../../x", "/etc/passwd", "C:/Windows"):
            with self.assertRaises(Refused):
                inside(self.tmp, bad)
        base, outside = self.tmp / "base", self.tmp / "outside"
        base.mkdir()
        outside.mkdir()
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(base / "j"), str(outside)], check=True,
                           capture_output=True)
        else:
            os.symlink(outside, base / "j")
        try:
            with self.assertRaisesRegex(Refused, "outside"):
                inside(base, "j/file")
        finally:
            (base / "j").rmdir() if os.name == "nt" else (base / "j").unlink()

    def test_agents_cannot_authorise_their_own_restricted_operations(self):
        h = self.project([agent("A", ["a.txt"], ["a"], approvals=["publish"]), agent("B", ["b.txt"], ["a"])],
                         {"a": command("README.md")})
        summary, _ = self.schedule(h)
        self.assertEqual(h.states(), {"A": "AWAITING_APPROVAL", "B": "COMPLETED"})
        pending = h.store.one("SELECT * FROM approvals WHERE status='pending'")
        self.assertTrue(pending["checkpoint"])
        for who in ("mock-1", "", "owner", INTRUDER):
            with self.assertRaises(Refused):
                h.decide(pending["id"], True, who)
        os.environ["HARNESS_AGENT_ID"] = "x"
        try:
            with self.assertRaises(Refused):
                h.decide(pending["id"], True, OWNER)
        finally:
            del os.environ["HARNESS_AGENT_ID"]
        h.decide(pending["id"], True, OWNER)
        self.assertEqual(h.states()["A"], "COMPLETED")

    def test_preauthorisation_and_denial(self):
        h = self.project([agent("A", ["a.txt"], ["a"], approvals=["publish"]),
                          agent("B", ["b.txt"], ["a"], approvals=["deploy"])], {"a": command("README.md")},
                         config={"approvals": {"preauthorized": [{"operation": "publish", "target": "A"}]}})
        self.schedule(h)
        self.assertEqual(h.states(), {"A": "COMPLETED", "B": "AWAITING_APPROVAL"})
        h.decide(h.store.one("SELECT id FROM approvals WHERE status='pending'")["id"], False, OWNER)
        self.assertEqual(h.states()["B"], "BLOCKED")

    def test_review_must_be_independent(self):
        h = self.project([agent("A", ["a.txt"], ["a"], review=True)], {"a": command("a.txt")})
        self.implement(h, "A", "one", {"a.txt": "a\n"})
        self.assertEqual(h.verify("A"), "PASSED")
        self.assertEqual(h.states()["A"], "AWAITING_VERIFICATION")
        with self.assertRaisesRegex(Refused, "author"):
            h.claim("A", "one")
        h.claim("A", "two")
        body = h.template("A")
        body["verdict"] = "approve"
        h.submit(body)
        self.assertEqual(h.states()["A"], "COMPLETED")
