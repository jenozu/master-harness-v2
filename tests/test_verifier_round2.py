"""Regressions for round-2 independent verification at 4161dc9 (NEW-1..NEW-5 and incomplete D-fixes)."""
import json
from pathlib import Path

from support import CHECK, OWNER, Case, agent, command, gitops, init_repo

from harness import hosted_ci
from harness.db import restore
from harness.executor import is_python_script, python_safe_flag, script_files
from harness.util import HarnessError, Refused

SIBLING = "import helper\nhelper.ok()\n"
HELPER = "def ok():\n    print('helper ok')\n"


class Round2(Case):
    def test_new1_a_branch_created_before_its_worktree_is_never_adopted(self):
        h = self.project([agent("A", ["a.txt"], ["a"]), {"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["r"]}],
                         {"a": command("a.txt"), "r": command("README.md")})
        for tid in ("A", "S"):  # someone creates the reserved branches with their own commit
            gitops.git(self.root, "branch", f"harness/synthetic/{tid}")
        with self.assertRaisesRegex(Refused, "never created it"):
            h.claim("A", "agent-1")
        self.schedule(h)
        self.assertEqual(h.states()["S"], "BLOCKED")
        self.assertEqual(h.store.one("SELECT COUNT(*) n FROM quarantine")["n"], 2)

    def test_new2_ignored_outputs_of_a_check_do_not_block_acceptance(self):
        writes_build = "import pathlib\npathlib.Path('build').mkdir(exist_ok=True)\n" \
                       "pathlib.Path('build/out.txt').write_text('x')\n"
        h = self.project([agent("A", ["a.txt"], ["b"], approvals=["publish"])],
                         {"b": {"argv": ["{python}", "build.py"]}},
                         files={"build.py": writes_build, ".gitignore": ".harness/\nbuild/\n"})
        self.schedule(h)
        self.assertEqual(h.states()["A"], "AWAITING_APPROVAL")
        (Path(h.task("A")["worktree"]) / "build").mkdir(exist_ok=True)
        (Path(h.task("A")["worktree"]) / "build" / "local.txt").write_text("after verification")
        h.decide(h.store.one("SELECT id FROM approvals WHERE status='pending'")["id"], True, OWNER)
        self.assertEqual(h.states()["A"], "COMPLETED")

    def test_new4_a_run_in_another_checkout_is_never_reused_as_evidence(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["a"]}], {"a": command("README.md")})
        manual = h.run_checks(["a"], {"main": self.root})[0]
        self.assertEqual(manual["status"], "PASSED")
        self.schedule(h)
        runs = h.store.all("SELECT task_id FROM runs ORDER BY id")
        self.assertEqual([r["task_id"] for r in runs], [None, "S"], "the task ran its own check")

    def test_d3_more_shapes(self):
        cases = {("{python}", "sub/../check.py"): ["check.py"], ("pypy3", "check.py"): ["check.py"],
                 ("python3-dbg", "check.py"): ["check.py"], ("deno", "run", "t.ts"): ["t.ts"],
                 ("bun", "run", "t.js"): ["t.js"], ("php", "-d", "x=1", "t.php"): ["t.php"],
                 ("node", "--inspect-port", "9229", "t.js"): ["t.js"]}
        for argv, want in cases.items():
            self.assertEqual(script_files({"argv": list(argv), "pinned_files": []}, self.tmp), want, argv)
        pkg = self.tmp / "pkg"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        (pkg / "chk.py").write_text("")
        self.assertEqual(script_files({"argv": ["{python}", "-mpkg.chk"], "pinned_files": []}, self.tmp),
                         ["pkg/__init__.py", "pkg/chk.py"])

    def test_d4_safe_path_follows_the_script_form_and_can_be_turned_off(self):
        import sys
        self.assertTrue(is_python_script({"argv": ["{python}", "check.py", "README.md", "-m"]}))
        self.assertFalse(is_python_script({"argv": ["{python}", "-m", "unittest"]}))
        flags, env = python_safe_flag({"argv": ["{python}", "check.py"]}, sys.executable)
        self.assertTrue(flags and env)
        self.assertEqual(python_safe_flag({"argv": ["{python}", "check.py"], "safe_path": False}, sys.executable),
                         ([], {}))
        # A script that imports its siblings opts out explicitly (visible at trust time).
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["t"]}],
                         {"t": {"argv": ["{python}", "tools/run.py"], "safe_path": False}},
                         files={"tools/run.py": SIBLING, "tools/helper.py": HELPER})
        self.assertEqual(h.run_checks(["t"], {"main": self.root}, reuse=False)[0]["status"], "PASSED")

    def test_d6_backup_without_identity_or_unverifiable_owner_is_refused(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["a"]}], {"a": command("README.md")})
        good = h.store.backup(self.tmp / "good.db")
        import sqlite3
        stripped = self.tmp / "stripped.db"
        h.store.backup(stripped)
        c = sqlite3.connect(stripped)
        c.execute("DELETE FROM meta WHERE key IN ('trust_record','owner_public')")
        c.commit()
        c.close()
        with self.assertRaisesRegex(HarnessError, "no project/owner identity"):
            restore(h.store, stripped)
        restore(h.store, good)  # same project, same owner: accepted
        self.assertTrue(h.trusted())

    def test_d8_long_continuation_text_is_redacted_before_truncation(self):
        token = "ghp_" + "Q" * 36
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        body = self.implement(h, "A", "agent-1", {"a.txt": "a\n"}, submit=False)
        h.submit({**body, "status": "continue", "recovery_instructions": "x" * 1490 + token})
        self.assertNotIn("ghp_QQQQ", json.dumps(h.store.all("SELECT * FROM tasks")))

    def test_d10_a_swapped_required_check_is_not_answered_from_cache(self):
        sha = "d" * 40
        snap = self.tmp / "ci.json"
        snap.write_text(json.dumps({sha: {"check_runs": [{"name": "build", "status": "completed",
                                                          "conclusion": "success", "head_sha": sha}]}}))
        h = self.project([], {}, config={"ci": {"required_hosted_checks": ["build"],
                                                "hosted_source": {"type": "file", "path": str(snap)}}})
        self.assertEqual(hosted_ci.gate(h, sha)["verdict"], hosted_ci.ELIGIBLE)
        h.project.ci["required_hosted_checks"] = ["security-scan"]
        self.assertEqual(hosted_ci.gate(h, sha)["verdict"], hosted_ci.BLOCKED)
        h.project.ci["required_hosted_checks"] = ["build"]
        h.project.ci["require_branch_rules"] = True
        self.assertEqual(hosted_ci.gate(h, sha)["verdict"], hosted_ci.BLOCKED)

    def test_d14_deep_or_mistyped_content_is_a_recorded_rejection(self):
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        body = self.implement(h, "A", "agent-1", {"a.txt": "a\n"}, submit=False)
        deep = []
        for _ in range(3000):
            deep = [deep]
        with self.assertRaises(Refused):
            h.submit({**body, "known_limitations": deep})
        self.assertEqual(h.store.one("SELECT COUNT(*) n FROM handoffs WHERE accepted=0")["n"], 1)
        h.submit(body)
        self.assertEqual(h.states()["A"], "AWAITING_VERIFICATION")
