"""Incremental verification: reuse what is unaffected, invalidate exactly what changed, and say why."""
import json
import os
from pathlib import Path
from unittest import mock

from support import CHECK, OWNER, Case, agent, command, gitops

from harness import ci, incremental

def commit(root, files, message="change"):
    for name, text in files.items():
        (Path(root) / name).parent.mkdir(parents=True, exist_ok=True)
        (Path(root) / name).write_text(text, encoding="utf-8", newline="\n")
    gitops.git(root, "add", "--", *files)
    gitops.git(root, *gitops.IDENTITY, "commit", "-qm", message)


class Incremental(Case):
    FILES = {"api/a.py": "1\n", "web/b.js": "1\n", "docs/x.md": "1\n"}
    CMDS = {"api": {**command("api/a.py"), "inputs": ["api/**"]},
            "web": {**command("web/b.js"), "inputs": ["web/**"]}}

    MAP = {"components": {"api": {"paths": ["api/**"], "checks": ["api"]},
                          "web": {"paths": ["web/**"], "checks": ["web"]}}}

    def setup_project(self, tasks=(), config=None):
        config = self.MAP if config is None else config  # scoped reuse across commits needs a component map
        h = self.project(list(tasks), self.CMDS, files=self.FILES, config=config)
        return h

    def run_both(self, h):
        return h.run_checks(["api", "web"], {"main": self.root}, checkout="verification")

    def test_unaffected_evidence_is_reused_after_a_code_change(self):
        h = self.setup_project()
        self.run_both(h)
        commit(self.root, {"web/b.js": "2\n"})
        decisions = {d["command"]: d for d in incremental.plan(h, ["api", "web"], {"main": self.root})["decisions"]}
        self.assertEqual(decisions["api"]["decision"], "reuse")
        self.assertEqual(decisions["web"]["decision"], "run")
        self.assertIn("web/b.js", decisions["web"]["reasons"][0])
        api, web = self.run_both(h)
        self.assertTrue(api["reused"])
        self.assertFalse(web["reused"])

    def test_dependency_changes_invalidate_selectively(self):
        h = self.setup_project()
        self.run_both(h)
        commit(self.root, {"requirements.txt": "x==1\n"})  # a lockfile counts as an input of every scoped check
        plan = incremental.plan(h, ["api", "web"], {"main": self.root})
        self.assertEqual(plan["to_run"], 2)
        self.assertTrue(all("requirements.txt" in d["reasons"][0] for d in plan["decisions"]))

    def test_compatible_commits_share_evidence(self):
        h = self.setup_project()
        first = self.run_both(h)
        commit(self.root, {"docs/x.md": "2\n"})
        commit(self.root, {"docs/x.md": "3\n"})
        again = self.run_both(h)
        self.assertEqual([r["id"] for r in again], [r["id"] for r in first])
        self.assertTrue(all(r["reused"] for r in again))

    def test_configuration_and_environment_changes_invalidate(self):
        h = self.setup_project()
        self.run_both(h)
        with mock.patch("platform.python_version", return_value="9.9.9"):
            d = incremental.decide(h, "api", {"main": self.root})
        self.assertEqual(d["decision"], "run")
        self.assertIn("Python version differs", d["reasons"])
        cmds = json.loads((self.root / ".harness" / "commands.json").read_text())
        cmds["commands"]["api"]["timeout"] = 30
        (self.root / ".harness" / "commands.json").write_text(json.dumps(cmds))
        h.project.load()
        h.trust(OWNER)
        d = incremental.decide(h, "api", {"main": self.root})
        self.assertEqual(d["decision"], "run")
        self.assertTrue(any("definition changed" in r for r in d["reasons"]))
        self.assertEqual(incremental.decide(h, "web", {"main": self.root})["decision"], "reuse")

    def test_interrupted_verification_resumes_without_repeating_completed_checks(self):
        cmds = {**self.CMDS, "third": command("README.md")}
        h = self.project([agent("A", ["api/**"], ["api", "web", "third"])], cmds, files=self.FILES)
        self.implement(h, "A", "agent-1", {"api/a.py": "2\n"})
        real = h.executor.run

        def crash_on_third(cid, *a, **k):
            if cid == "third":
                raise KeyboardInterrupt  # the machine shuts down during the third check
            return real(cid, *a, **k)

        with mock.patch.object(h.executor, "run", side_effect=crash_on_third):
            with self.assertRaises(KeyboardInterrupt):
                h.verify("A")
        self.assertEqual(h.states()["A"], "VERIFYING")
        h.reconcile()  # restart recovery
        self.assertEqual(h.states()["A"], "AWAITING_VERIFICATION")
        self.assertEqual(h.verify("A"), "PASSED")
        m = h.last_metrics
        self.assertEqual((m["checks_selected"], m["checks_reused"], m["checks_executed"]), (3, 2, 1))
        self.assertEqual(h.store.one("SELECT COUNT(*) n FROM runs")["n"], 3, "no completed check ran twice")

    def test_targeted_reassessment_lists_only_affected_work(self):
        h = self.setup_project([agent("API", ["api/**"], ["api"]), agent("WEB", ["web/**"], ["web"]),
                                agent("UI", ["ui/**"], ["web"], depends_on=["WEB"])],
                               config={"components": {"api": {"paths": ["api/**"], "checks": ["api"]},
                                                      "web": {"paths": ["web/**", "ui/**"], "checks": ["web"]}}})
        since = gitops.rev(self.root)
        commit(self.root, {"api/a.py": "2\n"})
        packet = incremental.reassessment(h, since)
        self.assertEqual(packet["changed_files"], ["api/a.py"])
        self.assertEqual([t["task"] for t in packet["affected_tasks"]], ["API"])
        self.assertEqual(sorted(t["task"] for t in packet["unaffected_tasks"]), ["UI", "WEB"])
        self.assertIn("web", packet["impact"]["omitted_reasons"])

    def test_broad_or_unmapped_changes_escalate_to_everything(self):
        h = self.setup_project(config={"components": {"api": {"paths": ["api/**"], "checks": ["api"]},
                                                      "web": {"paths": ["web/**"], "checks": ["web"]}}})
        base = gitops.rev(self.root)
        commit(self.root, {"pyproject.toml": "[project]\n"})
        broad = ci.plan(h.project, h.store, base)
        self.assertEqual(sorted(c["command"] for c in broad["checks"]), ["api", "web"])
        self.assertTrue(broad["conservative_reasons"])
        release = ci.plan(h.project, h.store, base, release=True)
        self.assertEqual(release["tier"], 4)

    def test_unsafe_reuse_is_refused(self):
        h = self.setup_project()
        manual = h.run_checks(["api"], {"main": self.root})[0]  # not a harness verification checkout
        d = incremental.decide(h, "api", {"main": self.root})
        self.assertEqual(d["decision"], "run")
        self.assertIn("clean harness checkout", d["reasons"][0])
        good = h.run_checks(["api"], {"main": self.root}, checkout="verification")[0]
        (h.project.dir / good["record"]["stdout"]["path"]).write_text("forged")
        d = incremental.decide(h, "api", {"main": self.root})
        self.assertEqual(d["decision"], "run")
        self.assertTrue(any("corrupted" in r for r in d["reasons"]))
        self.assertNotEqual(manual["id"], good["id"])
