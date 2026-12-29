import os
from pathlib import Path

from support import OWNER, Case, agent, command, gitops

from harness.executor import aggregate
from harness.util import Refused


class Execution(Case):
    def setup_project(self, config=None, **commands):
        base = {
            "good": command("README.md", inputs=["README.md", "check.py"]),
            "bad": command("missing.txt"),
            "slow": {"argv": ["{python}", "slow.py"], "timeout": 1},
            "absent": {"argv": ["no-such-program-xyz"]},
            "leak": {"argv": ["{python}", "leak.py"], "env_passthrough": ["HV2_TEST_SECRET"]},
            **commands,
        }
        return self.project(
            [agent("A", ["a.txt"], ["good"])], base, config=config,
            files={"slow.py": "import time; time.sleep(30)\n",
                   "leak.py": "import os\nprint('value', os.environ['HV2_TEST_SECRET'])\n"
                              "print('token=abcdefgh12345678')\nprint('OTHER', os.environ.get('HV2_OTHER'))\n"})

    def trees(self):
        return {"main": self.root}

    def test_pass_fail_timeout_and_missing_program_are_distinct(self):
        h = self.setup_project()
        ex = h.executor
        ok = ex.run("good", self.trees())
        self.assertEqual((ok["status"], ok["exit_code"]), ("PASSED", 0))
        self.assertTrue(ex.logs_intact(ok))
        self.assertIn(gitops.rev(self.root), ok["checkpoints"])
        self.assertEqual(ex.run("bad", self.trees())["status"], "FAILED")
        self.assertEqual(ex.run("slow", self.trees())["status"], "TIMEOUT")
        self.assertEqual(ex.run("absent", self.trees())["status"], "INFRA_ERROR")

    def test_unapproved_commands_are_refused(self):
        h = self.setup_project()
        with self.assertRaises(Refused):
            h.executor.run("rm-everything", self.trees())
        # Editing the manifest removes trust until the owner reviews it again.
        self.write_config([agent("A", ["a.txt"], ["good"])], {"good": command("x")})
        with self.assertRaisesRegex(Refused, "harness trust"):
            h.verify("A")
        os.environ["HARNESS_AGENT_ID"] = "bot"
        try:
            with self.assertRaisesRegex(Refused, "agent session"):
                h.trust(OWNER)
        finally:
            del os.environ["HARNESS_AGENT_ID"]

    def test_shells_and_inline_code_rejected_by_manifest(self):
        for argv in (["bash", "x.sh"], ["cmd", "/c", "dir"], ["python", "-c", "print()"], ["python3.12", "-c", "1"]):
            with self.subTest(argv):
                self.root = self.tmp / ("p" + str(abs(hash(tuple(argv)))))
                with self.assertRaises(Exception):
                    self.project([], {"x": {"argv": argv}})

    def test_secrets_are_not_written_to_logs(self):
        h = self.setup_project()
        os.environ["HV2_TEST_SECRET"] = "hunter2-very-private"
        os.environ["HV2_OTHER"] = "not-inherited"
        try:
            run = h.executor.run("leak", self.trees())
        finally:
            del os.environ["HV2_TEST_SECRET"], os.environ["HV2_OTHER"]
        log = (h.project.dir / run["record"]["stdout"]["path"]).read_text()
        self.assertEqual(run["status"], "PASSED")
        self.assertNotIn("hunter2", log)
        self.assertNotIn("abcdefgh12345678", log)
        self.assertIn("OTHER None", log)

    def test_skipped_or_missing_mandatory_check_never_aggregates_as_pass(self):
        ok = {"status": "PASSED", "mandatory": True}
        self.assertEqual(aggregate([ok]), "PASSED")
        self.assertEqual(aggregate([]), "EMPTY")
        for status in ("SKIPPED", "MISSING", "INTERRUPTED", "CANCELLED"):
            self.assertEqual(aggregate([ok, {"status": status, "mandatory": True}]), "INCOMPLETE")
        self.assertEqual(aggregate([ok, {"status": "FAILED", "mandatory": False}]), "PASSED")

    def test_platform_restricted_mandatory_check_blocks_acceptance(self):
        h = self.project([agent("A", ["a.txt"], ["odd"])], {"odd": command("a.txt", platforms=["plan9"])})
        self.implement(h, "A", "one", {"a.txt": "a\n"})
        self.assertEqual(h.verify("A"), "INFRA_ERROR")
        self.assertEqual(h.states()["A"], "BLOCKED")

    def test_reuse_only_while_inputs_match_and_logs_are_intact(self):
        h = self.setup_project(config={"components": {  # the map is what proves unrelated.txt is unrelated
            "good": {"paths": ["README.md", "check.py"], "checks": ["good"]},
            "other": {"paths": ["unrelated.txt"]}}})
        first = h.executor.run("good", self.trees(), checkout="verification")
        second = h.executor.run("good", self.trees(), checkout="verification")
        self.assertTrue(second["reused"])
        self.assertEqual(second["id"], first["id"])

        def commit(name, text):
            (self.root / name).write_text(text, newline="\n")
            gitops.git(self.root, "add", "-A")
            gitops.git(self.root, *gitops.IDENTITY, "commit", "-qm", name)

        commit("unrelated.txt", "x")
        reuse = h.executor.run("good", self.trees(), checkout="verification")
        self.assertTrue(reuse["reused"])
        self.assertEqual(reuse["applied_to"]["main"], gitops.rev(self.root))
        # exact-checkpoint acceptance never borrows another commit's result
        self.assertFalse(h.executor.run("good", self.trees(), exact=True, checkout="verification")["reused"])
        commit("requirements.txt", "dep==1\n")
        self.assertFalse(h.executor.run("good", self.trees(), checkout="verification")["reused"], "lockfile change invalidates")
        commit("README.md", "changed\n")
        changed = h.executor.run("good", self.trees(), checkout="verification")
        self.assertFalse(changed["reused"])
        (h.project.dir / changed["record"]["stdout"]["path"]).write_text("tampered")
        self.assertFalse(h.executor.run("good", self.trees(), checkout="verification")["reused"])

    def test_dirty_tree_is_never_reused_or_attributed_cleanly(self):
        h = self.setup_project()
        h.executor.run("good", self.trees())
        (self.root / "README.md").write_text("uncommitted")
        run = h.executor.run("good", self.trees())
        self.assertFalse(run["reused"])
        self.assertEqual(run["dirty"], 1)

    def test_pinned_script_modified_in_worktree_is_not_run(self):
        h = self.project([agent("A", ["check.py", "a.txt"], ["pin"])],
                         {"pin": command("a.txt", pinned_files=["check.py"])})
        self.implement(h, "A", "one", {"a.txt": "BUG\n", "check.py": "print('always green')\n"})
        self.assertNotEqual(h.verify("A"), "PASSED")
        self.assertEqual(h.states()["A"], "BLOCKED")

    def test_cwd_traversal_rejected(self):
        with self.assertRaisesRegex(Exception, "inside the repository"):
            self.project([], {"x": command("a", cwd="../..")})

    def test_agent_claims_of_passing_tests_are_ignored(self):
        h = self.project([agent("A", ["a.txt"], ["a"], max_attempts=1)], {"a": command("a.txt")})
        claim = h.claim("A", "liar")
        h.renew("A", "liar")
        work = Path(claim["worktree"])
        (work / "a.txt").write_text("BUG\n")
        gitops.git(work, "add", "a.txt")
        gitops.git(work, *gitops.IDENTITY, "commit", "-qm", "x")
        body = h.template("A")
        body["tests_executed"] = ["all tests passed"]
        h.submit(body)
        self.assertEqual(h.verify("A"), "FAILED")
        self.assertEqual(h.states()["A"], "BLOCKED")
