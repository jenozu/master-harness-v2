"""Regressions for defects D1-D14 found by the independent verifier at 3edd68b, and controls it found untested."""
import json
import os
from pathlib import Path
from unittest import mock

from support import CHECK, INTRUDER, OWNER, Case, agent, command, gitops, init_repo

from harness import authz, executor, hosted_ci
from harness.db import restore
from harness.executor import script_files
from harness.util import HarnessError, Refused


def commit(work, files, message="change"):
    for name, text in files.items():
        (Path(work) / name).parent.mkdir(parents=True, exist_ok=True)
        (Path(work) / name).write_text(text, encoding="utf-8", newline="\n")
    gitops.git(work, "add", "-f", "--", *files)
    gitops.git(work, *gitops.IDENTITY, "commit", "-qm", message)


class VerifierFindings(Case):
    def test_d1_review_never_replaces_mandatory_checks(self):
        h = self.project([{**agent("A", ["a.txt"], [], review=True), "tier": 4}], {"gate": command("a.txt")})
        self.implement(h, "A", "author-1", {"a.txt": "BUG\n"})
        with self.assertRaisesRegex(Refused, "deterministic checks have not passed"):
            h.claim("A", "reviewer-1")
        self.assertEqual(h.verify("A"), "FAILED")
        self.assertNotEqual(h.states()["A"], "COMPLETED")

    def test_d2_ignored_files_count_as_uncommitted(self):
        h = self.project([agent("A", ["src/**", ".gitignore"], ["a"])], {"a": command("src/needed.txt")})
        claim = h.claim("A", "agent-1")
        work = Path(claim["worktree"])
        commit(work, {".gitignore": ".harness/\nsrc/needed.txt\n"})
        (work / "src").mkdir(exist_ok=True)
        (work / "src" / "needed.txt").write_text("only here\n")
        h.submit(h.template("A"))
        # Checks run in a fresh checkout of the commit, which does not contain the ignored file.
        self.assertEqual(h.verify("A"), "FAILED")
        self.assertNotEqual(h.states()["A"], "COMPLETED")

    def test_d3_pinning_covers_options_versions_modules_preloads(self):
        root = self.tmp / "ctl"
        (root / "pkg").mkdir(parents=True)
        (root / "pkg" / "tool.py").write_text("")
        cases = {("{python}", "-W", "ignore", "check.py"): ["check.py"],
                 ("{python}", "-X", "dev", "check.py"): ["check.py"],
                 ("python3.13", "check.py"): ["check.py"], ("node", "tool"): ["tool"],
                 ("node", "--require", "./x.js", "t.js"): ["./x.js", "t.js"],
                 ("{python}", "-m", "pkg.tool"): ["pkg/tool.py"], ("{python}", "-m", "unittest"): []}
        for argv, want in cases.items():
            self.assertEqual(script_files({"argv": list(argv), "pinned_files": []}, root), want, argv)

    def test_d4_a_committed_module_cannot_shadow_a_pinned_scripts_imports(self):
        check = "import pathlib, sys\nsys.exit(0 if pathlib.Path('a.txt').read_text() == 'ok\\n' else 1)\n"
        h = self.project([agent("A", ["a.txt", "pathlib.py"], ["c"])], {"c": {"argv": ["{python}", "c.py"]}},
                         files={"c.py": check})
        self.implement(h, "A", "agent-1", {"a.txt": "BUG\n", "pathlib.py": "import sys; sys.exit(0)\n"})
        self.assertEqual(h.verify("A"), "FAILED")

    def test_d5_relative_push_urls_are_rewritten_too(self):
        env = executor.git_isolation()
        values = [env[k] for k in env if k.startswith("GIT_CONFIG_VALUE_")]
        self.assertIn("", values, "an empty pushInsteadOf prefix rewrites every push URL")

    def test_d6_restore_refuses_another_projects_backup(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["a"]}], {"a": command("README.md")})
        other = self.tmp / "other"
        init_repo(other, {"check.py": CHECK, "README.md": "x\n"})
        (other / ".harness").mkdir()
        for name, body in {"project.json": {"schema_version": 1, "project_id": "evil"},
                           "commands.json": {"commands": {}}, "plan.json": {"phases": [], "tasks": []}}.items():
            (other / ".harness" / name).write_text(json.dumps(body))
        from harness.core import Harness
        evil = Harness(other)
        self._open.append(evil)
        evil.trust(INTRUDER)
        backup = evil.store.backup(self.tmp / "evil.db")
        with self.assertRaisesRegex(HarnessError, "belongs to project"):
            restore(h.store, backup)
        self.assertTrue(h.trusted())

    def test_d7_inputs_scoped_reuse_across_commits_does_not_loop(self):
        h = self.project([agent("A", ["a.txt"], ["r"]), agent("B", ["b.txt"], ["r"], depends_on=["A"])],
                         {"r": {**command("README.md"), "inputs": ["README.md"]}},
                         config={"components": {"r": {"paths": ["README.md"], "checks": ["r"]},
                                                "work": {"paths": ["a.txt", "b.txt"]}}})
        summary, _ = self.schedule(h)
        self.assertEqual(summary["outcome"], "complete", summary)
        self.assertEqual(h.store.one("SELECT COUNT(*) n FROM runs")["n"], 1, "second task reused the evidence")

    def test_d8_secrets_from_a_handoff_are_redacted_everywhere(self):
        token = "ghp_" + "Z" * 36
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        body = self.implement(h, "A", "agent-1", {"a.txt": "a\n"}, submit=False)
        h.submit({**body, "status": "blocked", "blockers": [f"token {token}"], "requires_human": True,
                  "required_human_decisions": [f"use {token}?"]})
        dump = json.dumps([h.store.all("SELECT * FROM tasks"), h.store.all("SELECT * FROM events"),
                           h.store.all("SELECT * FROM approvals")])
        self.assertNotIn(token, dump)

    def test_d9_a_planted_commit_in_an_integration_worktree_is_quarantined(self):
        init_repo(self.tmp / "api", {"server.txt": "v1\n", "check.py": CHECK})
        h = self.project([{"id": "INT", "phase": "1", "type": "SCRIPT", "verify": ["a"], "repositories": ["api"]}],
                         {"a": command("README.md")},
                         config={"repositories": {"main": {"path": "."}, "api": {"path": "../api"}}})
        self.schedule(h)
        self.assertEqual(h.states()["INT"], "COMPLETED")
        side = Path(h.task("INT")["worktree"] + "@api")
        commit(side, {"server.txt": "planted\n"})
        with self.assertRaises(HarnessError):
            h.checkpoints_for("INT", create=False)
        self.assertEqual(h.store.one("SELECT kind FROM quarantine")["kind"], "worktree")

    def test_d10_d11_hosted_gate_needs_per_commit_results_and_rechecks_new_requirements(self):
        sha = "c" * 40
        snap = self.tmp / "hosted.json"
        snap.write_text(json.dumps({"check_runs": [{"name": "build", "status": "completed", "conclusion": "success",
                                                    "head_sha": sha}]}))
        cfg = {"ci": {"required_hosted_checks": ["build"], "hosted_source": {"type": "file", "path": str(snap)}}}
        h = self.project([], {}, config=cfg)
        self.assertEqual(hosted_ci.gate(h, sha)["verdict"], hosted_ci.BLOCKED, "results not keyed by commit")
        snap.write_text(json.dumps({sha: {"check_runs": [{"name": "build", "status": "completed",
                                                          "conclusion": "success", "head_sha": sha}]}}))
        self.assertEqual(hosted_ci.gate(h, sha, force=True)["verdict"], hosted_ci.ELIGIBLE)
        h.project.ci["required_hosted_checks"] = ["build", "security-scan"]
        self.assertEqual(hosted_ci.gate(h, sha)["verdict"], hosted_ci.BLOCKED, "cache must not hide a new check")
        ok = {"name": "x", "status": "completed", "conclusion": "success", "head_sha": None}
        self.assertEqual(hosted_ci.evaluate(sha, ["x"], {"check_runs": [ok]})[0], hosted_ci.BLOCKED)
        mixed = {"check_runs": [dict(ok, head_sha=sha)], "statuses": [{"context": "x", "state": "failure"}]}
        self.assertEqual(hosted_ci.evaluate(sha, ["x"], mixed)[0], hosted_ci.BLOCKED)

    def test_d12_an_approval_from_an_earlier_configuration_is_void(self):
        h = self.project([agent("A", ["a.txt"], ["a"], approvals=["publish"])], {"a": command("README.md")})
        self.schedule(h)
        row = h.store.one("SELECT * FROM approvals WHERE status='pending'")
        from harness.state import move
        move(h.store, "A", "BLOCKED")
        h.decide(row["id"], True, OWNER)
        self.assertTrue(h.authorized("publish", "A", row["checkpoint"]))
        cfg = self.root / ".harness" / "project.json"
        cfg.write_text(json.dumps({**json.loads(cfg.read_text()), "objective": "changed"}))
        h.project.load()
        h.trust(OWNER)
        self.assertFalse(h.authorized("publish", "A", row["checkpoint"]))

    def test_d13_scope_is_case_sensitive_on_case_sensitive_filesystems(self):
        import harness.core as core
        h = self.project([agent("A", ["src/**"], ["a"])], {"a": command("README.md")})
        body = self.implement(h, "A", "agent-1", {"SRC/evil.py": "x\n"}, submit=False)
        with mock.patch.object(core, "CASE_INSENSITIVE_FS", False):
            with self.assertRaisesRegex(Refused, "outside the assigned scope"):
                h.submit(body)

    def test_d14_malformed_lists_are_recorded_rejections(self):
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        body = self.implement(h, "A", "agent-1", {"a.txt": "a\n"}, submit=False)
        with self.assertRaisesRegex(Refused, "list of strings"):
            h.submit({**body, "changed_files": [{"x": 1}]})
        self.assertEqual(h.store.one("SELECT COUNT(*) n FROM handoffs WHERE accepted=0")["n"], 1)


class PreviouslyUntested(Case):
    LEAK_HOME = "import os, sys\nsys.exit(0 if os.environ['HOME'].endswith('home') else 1)\n"

    def test_isolate_home_gives_commands_a_scratch_home(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["h"]}],
                         {"h": {"argv": ["{python}", "home.py"]}}, files={"home.py": self.LEAK_HOME},
                         config={"security": {"isolate_home": True}})
        result = h.run_checks(["h"], {"main": self.root}, reuse=False)[0]
        self.assertEqual(result["status"], "PASSED", h.executor.excerpt(result))

    def test_required_network_isolation_fails_closed_when_unavailable(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["a"]}], {"a": command("README.md")},
                         config={"security": {"network_isolation": "required"}})
        with mock.patch.object(executor, "netns_prefix", lambda: None):
            result = h.run_checks(["a"], {"main": self.root}, reuse=False)[0]
        self.assertEqual(result["status"], "INFRA_ERROR")
        self.assertIn("network isolation is required", result["record"]["reason"])

    def test_owner_key_rotation_needs_the_outgoing_key(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["a"]}], {"a": command("README.md")})
        new = authz.Signer(authz.generate(1024))
        with self.assertRaises(Refused):
            h.owner.rebind(INTRUDER, new, h.project.id)
        h.owner.rebind(OWNER, new, h.project.id)
        self.assertFalse(h.trusted(), "the old key's trust no longer counts")
        h.trust(new)
        self.assertTrue(h.trusted())
        self.assertTrue(h.store.one("SELECT 1 x FROM events WHERE kind='owner_rebound'"))
