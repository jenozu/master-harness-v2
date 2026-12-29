import json
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

from support import OWNER, CHECK, Case, agent, command, gitops, init_repo

from harness import ci, dashboard, discover

REPO = Path(__file__).resolve().parent.parent
CONTRACT = """import os, pathlib, sys
a = pathlib.Path(os.environ["HARNESS_REPO_MAIN"], "client.txt").read_text().strip()
b = pathlib.Path(os.environ["HARNESS_REPO_API"], "server.txt").read_text().strip()
sys.exit(0 if a == b else 1)
"""


class Impact(Case):
    def setUp(self):
        super().setUp()
        config = {"components": {"contract": {"paths": ["contract/**"], "checks": ["t-contract"]},
                                 "api": {"paths": ["api/**"], "depends_on": ["contract"], "checks": ["t-api"]},
                                 "web": {"paths": ["web/**"], "checks": ["t-web"]}},
                  "ci": {"required_hosted_checks": ["security-scan"]}}
        self.h = self.project([], {n: command("README.md", inputs=["**/*"]) for n in ("t-contract", "t-api", "t-web")},
                              config=config)

    def plan(self, *files, tier=2):
        result = ci.plan(self.h.project, self.h.store, "HEAD", files=list(files), tier=tier)
        return {c["command"] for c in result["checks"]}, result

    def test_selection_and_conservative_fallback(self):
        everything = {"t-contract", "t-api", "t-web"}
        self.assertEqual(self.plan("docs/x.md", "README.md")[0], set())
        self.assertEqual(self.plan("docs/conf.py")[0], {"t-contract", "t-api", "t-web"})
        self.assertEqual(self.plan("CMakeLists.txt")[0], {"t-contract", "t-api", "t-web"})
        self.assertEqual(self.plan("web/a.js")[0], {"t-web"})
        self.assertEqual(self.plan("contract/schema.json")[0], {"t-contract", "t-api"})
        self.assertEqual(self.plan("contract/schema.json", tier=1)[0], {"t-contract"})
        self.assertEqual(self.plan("mystery.bin")[0], everything)
        self.assertEqual(self.plan("web/package-lock.json")[0], everything)
        self.assertEqual(self.plan(".github/workflows/x.yml")[0], everything)
        self.assertEqual(self.plan("docs/x.md", tier=4)[0], everything)

    def test_hosted_checks_are_never_silently_replaced(self):
        _, result = self.plan("web/a.js")
        self.assertEqual(result["hosted_required"], ["security-scan"])

    def test_bad_base_falls_back_to_everything(self):
        result = ci.plan(self.h.project, self.h.store, "no-such-ref")
        self.assertEqual(len(result["checks"]), 3)
        self.assertTrue(result["conservative_reasons"])

    def test_lockfile_change_invalidates_previous_evidence(self):
        h = self.h
        h.executor.run("t-web", {"main": self.root}, checkout="verification")  # validated evidence (QA02-F5)
        _, result = self.plan("web/a.js")
        self.assertIn("applies (validated", result["checks"][0]["evidence"])
        (self.root / "requirements.lock").write_text("x")
        (self.root / "requirements.txt").write_text("x")
        gitops.git(self.root, "add", "-A")
        gitops.git(self.root, *gitops.IDENTITY, "commit", "-qm", "lock")
        _, result = self.plan("web/a.js")
        self.assertEqual(result["checks"][0]["evidence"], "must run")


class MultiRepository(Case):
    def build(self, server_value):
        init_repo(self.tmp / "api", {"server.txt": "v1\n", "check.py": CHECK})
        h = self.project(
            [agent("WEB", ["client.txt"], ["web"]),
             {**agent("API", ["server.txt"], ["api"]), "repository": "api"},
             {"id": "INT", "phase": "1", "type": "SCRIPT", "verify": ["compat"], "repositories": ["api"],
              "depends_on": ["WEB", "API"], "tier": 4}],
            {"web": command("client.txt"), "api": command("server.txt", repository="api"),
             "compat": {"argv": ["{python}", "contract.py"]}},
            config={"repositories": {"main": {"path": "."}, "api": {"path": "../api"}}},
            files={"contract.py": CONTRACT})
        summary, _ = self.schedule(h, {"WEB": [{"writes": {"client.txt": "v2\n"}}],
                                       "API": [{"writes": {"server.txt": server_value}}]})
        return h, summary

    def test_compatible_checkpoints_are_integrated_and_recorded(self):
        h, summary = self.build("v2\n")
        self.assertEqual(summary["outcome"], "complete")
        run = h.store.one("SELECT checkpoints FROM runs WHERE command_id='compat'")
        self.assertEqual(sorted(json.loads(run["checkpoints"])), ["api", "main"])

    def test_final_acceptance_runs_every_mandatory_check(self):
        h, _ = self.build("v2\n")
        final = h.store.all("SELECT command_id FROM runs WHERE task_id='INT'")
        self.assertEqual(sorted(r["command_id"] for r in final), ["api", "compat", "web"])

    def test_each_repository_green_but_incompatible_is_not_complete(self):
        h, summary = self.build("v3\n")
        self.assertEqual(h.states(), {"WEB": "COMPLETED", "API": "COMPLETED", "INT": "BLOCKED"})
        self.assertEqual(summary["outcome"], "blocked")


class CommandLine(Case):
    def harness(self, *args, cwd=None, env=None):
        import os
        home = self.tmp / "owner-home"
        if not (home / "owner.key").exists():
            from harness import authz
            authz.create_key_file("test passphrase", bits=1024, path=home / "owner.key", iterations=1000)
        return subprocess.run([sys.executable, "-m", "harness", *args, "--project", str(cwd or self.root)],
                              cwd=REPO, capture_output=True, text=True, encoding="utf-8", timeout=120,
                              stdin=subprocess.DEVNULL, env={**os.environ, "HARNESS_OWNER_HOME": str(home),
                                                             **(env or {})})

    def test_exit_codes_and_owner_gates(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["a"]}],
                         {"a": command("README.md")}, trust=False)
        self.assertEqual(self.harness("start").returncode, 3)
        denied = self.harness("trust")
        self.assertEqual(denied.returncode, 3, "a non-interactive process cannot trust")
        self.assertIn("interactive terminal", denied.stderr)
        h.trust(OWNER)
        self.assertEqual(self.harness("start", "--dry-run").returncode, 0)
        self.assertEqual(h.store.one("SELECT COUNT(*) n FROM runs")["n"], 0, "dry run executes nothing")
        self.assertEqual(self.harness("start").returncode, 0)
        self.assertEqual(json.loads(self.harness("status", "--json").stdout)["verified_completion"]["completed"], 1)
        self.assertEqual(self.harness("checks", "run", "a").returncode, 0)
        self.assertEqual(self.harness("checks", "run", "nope").returncode, 3)
        self.assertEqual(self.harness("doctor").returncode, 0)
        self.assertEqual(self.harness("task", "claim").returncode, 4)
        self.harness("pause")
        self.assertEqual(self.harness("start").returncode, 5)
        self.assertEqual(self.harness("resume").returncode, 0)

    def test_init_discover_and_plan_import_execute_nothing(self):
        init_repo(self.root, {"tests/test_x.py": "raise SystemExit('executed!')\n",
                              "package.json": json.dumps({"scripts": {"test": "exit 1"}}),
                              "ROADMAP.md": "## One\n- [x] done\n- [ ] next\n## Two\n- [ ] later\n"})
        self.assertEqual(self.harness("init").returncode, 0)
        self.assertEqual(self.harness("discover", "--write").returncode, 0)
        proposed = json.loads((self.root / ".harness/commands.proposed.json").read_text())["commands"]
        self.assertEqual(proposed["test"]["argv"][:3], ["{python}", "-m", "unittest"])
        self.assertEqual(self.harness("plan", "import", str(self.root / "ROADMAP.md")).returncode, 0)
        draft = json.loads((self.root / ".harness/plan.draft.json").read_text())
        self.assertEqual([t["type"] for t in draft["tasks"]], ["HUMAN", "HUMAN"])
        self.assertEqual(draft["phases"][1]["depends_on"], ["1"])
        self.assertEqual(self.harness("validate").returncode, 0)

    def test_dashboard_is_loopback_and_escaped(self):
        h = self.project([{"id": "S", "phase": "1", "type": "HUMAN", "title": "<script>x</script>"}], {})
        srv = dashboard.server(h, 0)
        self.addCleanup(srv.server_close)
        self.assertEqual(srv.server_address[0], "127.0.0.1")
        thread = threading.Thread(target=srv.handle_request)
        thread.start()
        page = urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/", timeout=30).read().decode()
        thread.join()
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("<script>", page)

class ManualRoute(Case):
    def test_cli_claim_commit_complete_with_committed_config_and_human_flag(self):
        init_repo(self.root, {"check.py": CHECK})
        self.write_config([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        (self.root / ".harness" / ".gitignore").write_text("state.db*\nruns/\npackets/\ninbox/\nhandoffs/\noutbox.json\n")
        gitops.git(self.root, "add", "-A")
        gitops.git(self.root, *gitops.IDENTITY, "commit", "-qm", "adopt harness")
        h = self.open()
        h.trust(OWNER)

        def cli(*args):
            r = subprocess.run([sys.executable, str(REPO / "harness_run.py"), *args, "-C", str(self.root)],
                               capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            return r.stdout

        cli("task", "claim", "A", "--agent", "claude-1")
        work = Path(h.live_claim("A")["worktree"])
        (work / "a.txt").write_text("a\n", newline="\n")
        gitops.git(work, "add", "a.txt")
        gitops.git(work, *gitops.IDENTITY, "commit", "-qm", "a")
        body = h.template("A")
        body.update(requires_human=True, required_human_decisions=["pick a name"])
        h.submit(body)
        cli("checks", "verify", "A")
        self.assertEqual(h.states()["A"], "AWAITING_APPROVAL")
        h.decide(h.store.one("SELECT id FROM approvals WHERE status='pending'")["id"], True, OWNER)
        self.assertEqual(h.states()["A"], "COMPLETED")
        self.assertIn("1/1 accepted", cli("status"))

    def test_task_complete_builds_the_handoff_from_git(self):
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        claim = h.claim("A", "gpt-1")
        work = Path(claim["worktree"])
        (work / "a.txt").write_text("a\n", newline="\n")
        gitops.git(work, "add", "a.txt")
        gitops.git(work, *gitops.IDENTITY, "commit", "-qm", "a")
        r = subprocess.run([sys.executable, str(REPO / "harness_run.py"), "task", "complete", "A", "--agent",
                            "gpt-1", "-C", str(self.root)], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(h.states()["A"], "AWAITING_VERIFICATION")
