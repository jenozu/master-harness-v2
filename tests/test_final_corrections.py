"""Regressions for the bounded final remediation (QA.01, QA.02, QA.03 reassessment findings).

Each test is the reassessment's own reproduction with the expectation inverted to the required behaviour.
"""
import json
import time

from support import OWNER, Case, agent, command, gitops

from harness import hosted_ci
from harness.util import ConfigError


def snapshot(path, head, conclusion, rid=1):
    path.write_text(json.dumps({head: {"check_runs": [{"name": "build", "status": "completed",
                                                       "conclusion": conclusion, "head_sha": head, "id": rid}]}}))


class IM01Acceptance(Case):
    """QA01-01, QA01-02, QA02-F4: one acceptance predicate for every completion path."""

    def test_qa01_01_expired_earlier_approval_blocks_the_final_decision(self):
        h = self.project([agent("A", ["a.txt"], ["a"], approvals=["publish", "deploy"])], {"a": command("README.md")})
        self.schedule(h)
        rows = h.store.all("SELECT * FROM approvals ORDER BY id")
        h.decide(rows[0]["id"], True, OWNER, expires_in=0.01)
        time.sleep(0.05)
        self.assertFalse(h.authorized(rows[0]["operation"], "A", rows[0]["checkpoint"]))
        h.decide(rows[1]["id"], True, OWNER)
        self.assertEqual(h.states()["A"], "AWAITING_APPROVAL")
        again = h.store.one("SELECT * FROM approvals WHERE status='pending'")
        self.assertEqual(again["operation"], rows[0]["operation"], "the expired decision is asked for again")
        h.decide(again["id"], True, OWNER)
        self.assertEqual(h.states()["A"], "COMPLETED")

    def test_qa01_02a_hosted_gate_is_reapplied_after_the_final_owner_decision(self):
        snap = self.tmp / "hosted.json"
        cfg = {"ci": {"required_hosted_checks": ["build"], "poll_seconds": 0,
                      "hosted_source": {"type": "file", "path": str(snap)}}}
        h = self.project([agent("A", ["a.txt"], ["a"], approvals=["publish"], tier=4)], {"a": command("README.md")},
                         config=cfg)
        head = self.implement(h, "A", "worker", {"a.txt": "ok"})["head_sha"]
        snapshot(snap, head, "success")
        h.verify("A")
        self.assertEqual(h.states()["A"], "AWAITING_APPROVAL")
        snapshot(snap, head, "failure", rid=2)  # a re-run turned red at the same commit
        h.decide(h.store.one("SELECT id FROM approvals WHERE status='pending'")["id"], True, OWNER)
        self.assertEqual(h.states()["A"], "AWAITING_APPROVAL")
        self.assertIn("waiting for required hosted checks", h.task("A")["note"])
        snapshot(snap, head, "success", rid=3)
        h.reconcile()
        self.assertEqual(h.states()["A"], "COMPLETED")

    def test_qa01_02b_cached_success_is_bounded_by_poll_seconds(self):
        snap = self.tmp / "hosted.json"
        h = self.project([], {}, config={"ci": {"required_hosted_checks": ["build"], "poll_seconds": 0,
                                                "hosted_source": {"type": "file", "path": str(snap)}}})
        head = gitops.rev(self.root)
        snapshot(snap, head, "success")
        self.assertEqual(hosted_ci.gate(h, head)["verdict"], hosted_ci.ELIGIBLE)
        snapshot(snap, head, "failure", rid=2)
        result = hosted_ci.gate(h, head)
        self.assertEqual(result["verdict"], hosted_ci.BLOCKED)
        self.assertFalse(result["cached"])

    def test_qa01_02c_rules_that_become_unknown_after_green_block(self):
        snap = self.tmp / "hosted.json"
        h = self.project([], {}, config={"ci": {"required_hosted_checks": ["build"], "poll_seconds": 0,
                                                "hosted_source": {"type": "file", "path": str(snap)}}})
        head = gitops.rev(self.root)
        snap.write_text(json.dumps({head: {"check_runs": [{"name": "build", "status": "completed",
                                                           "conclusion": "success", "head_sha": head, "id": 1}],
                                           "required_by_rules": ["build"]}}))
        self.assertEqual(hosted_ci.gate(h, head)["verdict"], hosted_ci.ELIGIBLE)
        h.project.ci["require_branch_rules"] = True
        snapshot(snap, head, "success")  # rules no longer readable
        self.assertEqual(hosted_ci.gate(h, head)["verdict"], hosted_ci.BLOCKED)
        snap.write_text(json.dumps({head: {"check_runs": [{"name": "build", "status": "completed",
                                                           "conclusion": "success", "head_sha": head, "id": 1}],
                                           "required_by_rules": ["build", "security"]}}))
        self.assertEqual(hosted_ci.gate(h, head)["verdict"], hosted_ci.BLOCKED, "a newly required check")

    def test_qa02_f4_release_tasks_run_every_mandatory_local_check(self):
        h = self.project([agent("REL", ["api/**"], ["api"], release=True)],
                         {"api": command("api/x.py"), "web": command("web/x.js")},
                         files={"api/x.py": "ok", "web/x.js": "BUG"})
        self.assertEqual(h.task("REL")["spec"]["tier"], 4)
        self.implement(h, "REL", "a", {"api/x.py": "ok2"})
        self.assertIn("web", h.required_checks("REL", h.task("REL")["spec"], h.checkpoints_for("REL")))
        self.assertEqual(h.verify("REL"), "FAILED")

    def test_qa02_f4_release_with_a_lower_tier_is_rejected(self):
        with self.assertRaisesRegex(ConfigError, "release: true requires tier 4"):
            self.project([agent("REL", ["a"], ["a"], release=True, tier=2)], {"a": command("README.md")})

    def test_human_tasks_still_complete_through_a_signed_decision(self):
        h = self.project([{"id": "H", "phase": "1", "type": "HUMAN", "title": "point DNS"}], {})
        self.schedule(h)
        self.assertEqual(h.states()["H"], "AWAITING_APPROVAL")
        h.decide(h.store.one("SELECT id FROM approvals WHERE status='pending'")["id"], True, OWNER)
        self.assertEqual(h.states()["H"], "COMPLETED")


CHAIN = {"components": {"shared": {"paths": ["shared/**"], "checks": ["shared"]},
                        "api": {"paths": ["api/**"], "checks": ["api"], "depends_on": ["shared"]},
                        "web": {"paths": ["web/**"], "checks": ["web"], "depends_on": ["api"]}}}


def commit(root, files, message="change"):
    from pathlib import Path
    for name, text in files.items():
        (Path(root) / name).parent.mkdir(parents=True, exist_ok=True)
        (Path(root) / name).write_text(text, encoding="utf-8", newline="\n")
    gitops.git(root, "add", "--", *files)
    gitops.git(root, *gitops.IDENTITY, "commit", "-qm", message)


class IM02Incremental(Case):
    """QA02-F1/F2/F3/F5 and N1: evidence validity follows dependencies, uncertainty and the real environment."""

    def chain(self, extra_files=None):
        cmds = {"shared": command("shared/x.py", inputs=["shared/**"]),
                "api": command("shared/x.py", "api/x.py", inputs=["api/**"]),
                "web": command("shared/x.py", "web/x.ts", inputs=["web/**"])}
        files = {"shared/x.py": "ok", "api/x.py": "ok", "web/x.ts": "ok", "tsconfig.json": "{}",
                 "NOTES.md": "x", **(extra_files or {})}
        h = self.project([], cmds, config=CHAIN, files=files)
        trees = {"main": self.root}
        h.run_checks(list(cmds), trees, checkout="verification")
        return h, trees

    def outcomes(self, h, trees, reuse):
        return [(r["command_id"], r["status"]) for r in h.run_checks(["api", "web"], trees, checkout="verification",
                                                                       reuse=reuse)]

    def test_qa02_f1_transitive_dependents_are_invalidated(self):
        from harness import incremental
        h, trees = self.chain()
        commit(self.root, {"shared/x.py": "BUG"})
        decisions = {d["command"]: d["decision"] for d in incremental.plan(h, ["api", "web"], trees)["decisions"]}
        self.assertEqual(decisions, {"api": "run", "web": "run"})
        self.assertEqual(self.outcomes(h, trees, True), self.outcomes(h, trees, False))
        self.assertEqual(self.outcomes(h, trees, True), [("api", "FAILED"), ("web", "FAILED")])

    def test_qa02_f2_uncertain_and_shared_configuration_invalidates(self):
        from harness import incremental
        for change in ({"tsconfig.json": '{"strict": true}'}, {"tools/gen.py": "new"}):
            with self.subTest(change=change):
                h, trees = self.chain()
                commit(self.root, change)
                plan = incremental.plan(h, ["shared", "api", "web"], trees)
                self.assertEqual(plan["to_reuse"], 0, plan["decisions"])
                self.tearDown()
                self.setUp()

    def test_qa02_f2_unrelated_component_and_docs_changes_still_reuse(self):
        from harness import incremental
        h, trees = self.chain()
        commit(self.root, {"web/x.ts": "ok2", "NOTES.md": "y"})
        decisions = {d["command"]: d["decision"] for d in incremental.plan(h, ["shared", "api", "web"], trees)["decisions"]}
        self.assertEqual(decisions, {"shared": "reuse", "api": "reuse", "web": "run"})

    def test_qa02_f2_missing_map_never_retains_a_stale_consumer_pass(self):
        from harness import ci, incremental
        h = self.project([], {"api": command("shared/x.py", "api/x.py", inputs=["api/**"])},
                         files={"shared/x.py": "ok", "api/x.py": "ok"})
        trees = {"main": self.root}
        h.run_checks(["api"], trees, checkout="verification")
        self.assertEqual(incremental.decide(h, "api", trees)["decision"], "reuse", "identical tree")
        base = gitops.rev(self.root)
        commit(self.root, {"shared/x.py": "BUG"})
        self.assertTrue(ci.plan(h.project, h.store, base)["conservative_reasons"])
        decision = incremental.decide(h, "api", trees)
        self.assertEqual(decision["decision"], "run")
        self.assertIn("shared/x.py", " ".join(decision["reasons"]))
        cached = h.run_checks(["api"], trees, checkout="verification")[0]
        self.assertFalse(cached["reused"])
        self.assertEqual(cached["status"], "FAILED")

    def test_qa02_f2_incomplete_map_counts_the_whole_tree(self):
        from harness import incremental
        cmds = {"api": command("shared/x.py", "api/x.py", inputs=["api/**"])}
        web = {"paths": ["shared/**"], "checks": []}
        maps = {"command in no component": {"shared": web},
                "component without paths": {"api": {"checks": ["api"]}, "shared": web}}
        for label, components in maps.items():
            with self.subTest(label):
                h = self.project([], cmds, config={"components": components},
                                 files={"shared/x.py": "ok", "api/x.py": "ok"})
                trees = {"main": self.root}
                h.run_checks(["api"], trees, checkout="verification")
                commit(self.root, {"shared/x.py": "BUG"})
                self.assertEqual(incremental.decide(h, "api", trees)["decision"], "run")
                self.tearDown()
                self.setUp()

    def test_qa02_f2_a_map_of_one_repository_does_not_scope_another(self):
        from harness import incremental
        from support import init_repo
        lib = self.tmp / "lib"
        init_repo(lib, {"shared/x.py": "ok"})
        config = {"repositories": {"main": {"path": "."}, "lib": {"path": str(lib)}},
                  "components": {"api": {"repository": "main", "paths": ["api/**"], "checks": ["api"]},
                                 "shared": {"paths": ["shared/**"]}}}  # names no repository: ambiguous
        h = self.project([], {"api": command("api/x.py", inputs=["api/**"], repository="main")},
                         config=config, files={"api/x.py": "ok"})
        trees = {"main": self.root, "lib": lib}
        h.run_checks(["api"], trees, checkout="verification")
        self.assertEqual(incremental.decide(h, "api", trees)["decision"], "reuse")
        commit(lib, {"shared/x.py": "changed"})
        self.assertEqual(incremental.decide(h, "api", trees)["decision"], "run")

    def test_qa02_f3_inherited_temp_directories_are_part_of_the_evidence(self):
        import os
        from unittest import mock
        from harness import incremental
        for var in ("TEMP", "TMP", "TMPDIR"):
            with self.subTest(var):
                stable, changed = self.tmp / "stable", self.tmp / "changed"
                stable.mkdir()
                changed.mkdir()
                script = f"import os, sys\nsys.exit(0 if os.environ.get('{var}') == {str(stable)!r} else 1)\n"
                with mock.patch.dict(os.environ, {var: str(stable)}):
                    h = self.project([], {"env": {"argv": ["{python}", "env.py"], "inputs": ["src/**"]}},
                                     files={"src/x.py": "ok", "env.py": script})
                    trees = {"main": self.root}
                    self.assertEqual(h.run_checks(["env"], trees, checkout="verification")[0]["status"], "PASSED")
                    os.environ[var] = str(changed)
                    decision = incremental.decide(h, "env", trees)
                    self.assertEqual(decision["decision"], "run")
                    self.assertIn(var, " ".join(decision["reasons"]))
                    self.assertEqual(h.run_checks(["env"], trees, checkout="verification")[0]["status"], "FAILED")
                    os.environ[var] = str(stable)
                    self.assertTrue(h.run_checks(["env"], trees, checkout="verification")[0]["reused"])
                self.tearDown()
                self.setUp()

    def test_qa02_f3_temp_directory_set_by_the_command_ignores_the_inherited_one(self):
        import os
        from unittest import mock
        from harness import incremental
        h = self.project([], {"t": command("src/x.py", inputs=["src/**"], env={"TMPDIR": str(self.tmp)})},
                         files={"src/x.py": "ok"})
        trees = {"main": self.root}
        h.run_checks(["t"], trees, checkout="verification")
        with mock.patch.dict(os.environ, {"TMPDIR": str(self.tmp / "elsewhere")}):
            self.assertEqual(incremental.decide(h, "t", trees)["decision"], "reuse")

    def test_qa02_f3_inherited_locale_is_part_of_the_evidence(self):
        import os
        from harness import incremental
        old = os.environ.get("LANG")
        self.addCleanup(lambda: os.environ.__setitem__("LANG", old) if old is not None else os.environ.pop("LANG", None))
        os.environ["LANG"] = "C"
        h = self.project([], {"loc": {"argv": ["{python}", "loc.py"], "inputs": ["src/**"]}},
                         files={"src/x.py": "ok", "loc.py": "import os, sys\nsys.exit(0 if os.environ.get('LANG') == 'C' else 1)\n"})
        trees = {"main": self.root}
        self.assertEqual(h.run_checks(["loc"], trees, checkout="verification")[0]["status"], "PASSED")
        os.environ["LANG"] = "qa02_changed"
        d = incremental.decide(h, "loc", trees)
        self.assertEqual(d["decision"], "run")
        self.assertIn("LANG", " ".join(d["reasons"]))
        self.assertEqual(h.run_checks(["loc"], trees, checkout="verification")[0]["status"], "FAILED")

    def test_qa02_f3_toolchain_program_identity_and_unverifiable_tools(self):
        import os
        from harness import incremental
        bindir = self.tmp / "tools"
        bindir.mkdir()
        tool = bindir / ("fakec.bat" if os.name == "nt" else "fakec")
        tool.write_text("v1")
        tool.chmod(0o755)
        old = os.environ["PATH"]
        os.environ["PATH"] = f"{bindir}{os.pathsep}{old}"
        self.addCleanup(lambda: os.environ.__setitem__("PATH", old))
        h = self.project([], {"t": {**command("src/x.py", inputs=["src/**"]), "toolchain": [tool.name]},
                              "u": {**command("src/x.py", inputs=["src/**"]), "toolchain": ["no-such-tool-qa02"]}},
                         files={"src/x.py": "ok"})
        trees = {"main": self.root}
        h.run_checks(["t", "u"], trees, checkout="verification")
        self.assertEqual(incremental.decide(h, "t", trees)["decision"], "reuse")
        self.assertEqual(incremental.decide(h, "u", trees)["decision"], "run", "unknown tool: never reused")
        tool.write_text("v2 (upgraded at the same path)")
        d = incremental.decide(h, "t", trees)
        self.assertEqual(d["decision"], "run")
        self.assertIn("program identity", " ".join(d["reasons"]))

    def test_qa02_task_level_false_pass_is_gone(self):
        cmds = {"shared": {"argv": ["{python}", "shared_check.py"], "inputs": ["shared/**"]},
                "api": command("shared/x.py", "api/x.py", inputs=["api/**"]),
                "web": command("shared/x.py", "web/x.ts", inputs=["web/**"])}
        h = self.project([agent("SEED", ["api/**"], ["shared", "api", "web"]),
                          agent("CHANGE", ["shared/**"], ["shared"], depends_on=["SEED"])], cmds, config=CHAIN,
                         files={"shared/x.py": "ok", "api/x.py": "ok", "web/x.ts": "ok",
                                "shared_check.py": "from pathlib import Path\nassert Path('shared/x.py').is_file()\n"})
        self.implement(h, "SEED", "a", {"api/x.py": "ok2"})
        self.assertEqual(h.verify("SEED"), "PASSED")
        h.accept("SEED")
        self.implement(h, "CHANGE", "b", {"shared/x.py": "BUG"})
        self.assertEqual(h.verify("CHANGE"), "FAILED")
        self.assertEqual(h.last_metrics["checks_reused"], 0)

    def test_policy_versioning_invalidates_older_evidence(self):
        from unittest import mock
        from harness import executor, incremental
        h, trees = self.chain()
        with mock.patch.object(executor, "KEY_POLICY", executor.KEY_POLICY + 1):
            d = incremental.decide(h, "api", trees)
        self.assertEqual(d["decision"], "run")
        self.assertIn("policy changed", d["reasons"][0])

    def test_file_mode_changes_invalidate_scoped_evidence(self):
        import os
        from harness import incremental
        h, trees = self.chain()
        gitops.git(self.root, "update-index", "--chmod=+x", "api/x.py")
        gitops.git(self.root, *gitops.IDENTITY, "commit", "-qm", "mode")
        self.assertEqual(incremental.decide(h, "api", trees)["decision"], "run")

    def test_qa02_f5_planner_and_packet_never_call_unvalidated_runs_applicable(self):
        from harness import ci, incremental
        h, trees = self.chain()
        base = gitops.rev(self.root)
        commit(self.root, {"web/x.ts": "ok2"})
        good = h.run_checks(["api"], trees, checkout="verification")[0]
        manual = h.run_checks(["shared"], trees)[0]  # not a harness verification checkout
        (h.project.dir / good["record"]["stdout"]["path"]).write_text("tampered")
        plan = {c["command"]: c for c in ci.plan(h.project, h.store, base, tier=4)["checks"]}
        for cid in ("api", "shared"):
            self.assertFalse(plan[cid]["evidence_validated"], cid)
            self.assertNotIn("applies", plan[cid]["evidence"])
        packet = incremental.reassessment(h, base)
        self.assertFalse(any("applies" in c["evidence"] for c in packet["impact"]["checks"]
                             if c["command"] in ("api", "shared")))
        self.assertTrue(manual["id"])


class IM03Scheduler(Case):
    """QA03-F01, QA03-F03: waiting on live workers, cancellation before pause, reaping."""

    def test_qa03_f01_long_running_worker_then_downstream_without_a_second_start(self):
        import sys
        from unittest import mock
        from harness.adapters import MockAdapter
        from harness.scheduler import Scheduler

        waits = []

        class Slow(MockAdapter):  # writes its handoff at once but keeps running for 600 scheduler waits
            def status(self, session_id):
                return "running" if len(waits) < 600 else "exited"

        h = self.project([agent("A", ["a.txt"], ["a"]), agent("B", ["b.txt"], ["b"], depends_on=["A"])],
                         {"a": command("a.txt"), "b": command("b.txt")})
        with mock.patch("harness.scheduler.time.sleep", side_effect=lambda _: waits.append(1)) as wait:
            result = Scheduler(h, {"slow": Slow("slow")}, log=lambda *_: None).run()
        self.assertGreater(wait.call_count, 500, "waited past the old 500-cycle boundary")
        self.assertEqual(result["outcome"], "complete", result)
        self.assertEqual(h.states(), {"A": "COMPLETED", "B": "COMPLETED"})

    def test_qa03_f03_pause_with_cancel_stops_and_reaps_the_worker(self):
        import sys
        from unittest import mock
        from harness.adapters import ProcessAdapter
        from harness.scheduler import Scheduler
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")},
                         files={"worker.py": "import time\ntime.sleep(20)\n"})
        adapter = ProcessAdapter("fake", {"argv": [sys.executable, "worker.py"]})
        s = Scheduler(h, {"fake": adapter}, log=lambda *_: None)
        original = s.cycle

        def cycle_then_pause():
            original()
            h.store.set_meta("paused", True)
            h.store.set_meta("cancel_requested", True)

        with mock.patch.object(s, "cycle", side_effect=cycle_then_pause):
            result = s.run()
        session = next(iter(adapter.sessions))
        self.assertEqual(result["outcome"], "paused")
        self.assertNotEqual(adapter.status(session), "running")
        self.assertIsNotNone(adapter.sessions[session][0].returncode, "reaped")
        self.assertEqual(h.states()["A"], "READY")
        self.assertIsNone(h.live_claim("A"))
        self.assertTrue(h.store.one("SELECT 1 x FROM events WHERE kind='worker_cancelled'"))
        h.store.set_meta("paused", False)  # resume continues normally
        from harness.adapters import MockAdapter
        self.assertEqual(Scheduler(h, {"mock": MockAdapter()}, log=lambda *_: None).run()["outcome"], "complete")

    def test_qa03_f03_unconfirmed_termination_keeps_the_claim(self):
        from unittest import mock
        from harness.adapters import Adapter
        from harness.scheduler import Scheduler

        class Stubborn(Adapter):
            level = "automated"

            def submit(self, harness, claim, packet):
                return {"session_id": "s1", "pid": None}

            def status(self, session_id):
                return "running"

            def wait_stopped(self, session_id, timeout=15):
                return False

        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        s = Scheduler(h, {"stubborn": Stubborn("stubborn")}, log=lambda *_: None)
        original = s.cycle

        def cycle_then_cancel():
            original()
            h.store.set_meta("paused", True)
            h.store.set_meta("cancel_requested", True)

        with mock.patch.object(s, "cycle", side_effect=cycle_then_cancel):
            s.run()
        self.assertEqual(h.live_claim("A")["status"], "stale")
        self.assertTrue(h.store.one("SELECT 1 x FROM events WHERE kind='cancel_unconfirmed'"))

    def test_wall_time_budget_is_explicit_and_keeps_claims(self):
        from unittest import mock
        from harness.adapters import Adapter
        from harness.scheduler import Scheduler

        class Running(Adapter):
            level = "automated"

            def submit(self, harness, claim, packet):
                return {"session_id": "s", "pid": None}

            def status(self, session_id):
                return "running"

        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        with mock.patch("harness.scheduler.time.sleep"):
            result = Scheduler(h, {"r": Running("r")}, log=lambda *_: None).run(max_seconds=0)
        self.assertEqual(result["outcome"], "budget")
        self.assertEqual(result["budget"]["kind"], "wall-time")
        self.assertEqual(h.live_claim("A")["status"], "active")

    def test_livelock_protection_still_stops_eventful_cycles_without_state_change(self):
        from unittest import mock
        from harness.scheduler import Scheduler
        h = self.project([{"id": "H", "phase": "1", "type": "HUMAN"}], {})
        s = Scheduler(h, {}, log=lambda *_: None)
        with mock.patch.object(s, "cycle", side_effect=lambda: h.store.event("noise")):
            result = s.run(max_cycles=5)
        self.assertEqual(result["budget"]["kind"], "livelock")


PROBE = """import os, sys, time
p = sys.argv[1]
try:
    fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
except FileExistsError:
    print("RESOURCE_COLLISION", flush=True); sys.exit(9)
try:
    with open(sys.argv[2], "a") as log:
        log.write(f"start {time.time()}\\n")
    time.sleep(0.7)
    with open(sys.argv[2], "a") as log:
        log.write(f"end {time.time()}\\n")
finally:
    os.close(fd); os.unlink(p)
"""
RENDEZVOUS = """import pathlib, sys, time
mine, other = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
mine.write_text("started")
deadline = time.time() + 60
while not other.exists():  # passes only if the other check is running at the same time
    if time.time() > deadline:
        print("NO_OVERLAP", flush=True); sys.exit(1)
    time.sleep(0.05)
"""
HOLDS = """import sqlite3, sys
db = sqlite3.connect(sys.argv[1])
rows = db.execute("SELECT name FROM resource_reservations").fetchall()
sys.exit(0 if ("gpu",) in rows else 1)
"""


class IM04Resources(Case):
    """QA03-F02: command resources are reserved for the real execution lifetime of every verification."""

    def two_tasks(self, res_a, res_b):
        cmds = {"a": {"argv": ["{python}", "probe.py", str(self.tmp / f"{res_a}.lock"), str(self.tmp / "a.log")],
                      "resources": [res_a], "resource_class": "database"},
                "b": {"argv": ["{python}", "probe.py", str(self.tmp / f"{res_b}.lock"), str(self.tmp / "b.log")],
                      "resources": [res_b], "resource_class": "database"}}
        h = self.project([agent("A", ["a.txt"], ["a"], max_attempts=1), agent("B", ["b.txt"], ["b"], max_attempts=1)],
                         cmds, files={"probe.py": PROBE})
        self.implement(h, "A", "first", {"a.txt": "a\n"})
        self.implement(h, "B", "second", {"b.txt": "b\n"})
        from harness.scheduler import Scheduler
        return h, Scheduler(h, {}, log=lambda *_: None).run()

    def interval(self, name):
        lines = (self.tmp / name).read_text().split()
        return float(lines[1]), float(lines[3])

    def test_same_resource_is_serialized_without_failure(self):
        h, result = self.two_tasks("test-database", "test-database")
        self.assertEqual(result["outcome"], "complete", result)
        logs = " ".join(h.executor.excerpt(r) for r in h.store.all("SELECT * FROM runs"))
        self.assertNotIn("RESOURCE_COLLISION", logs)
        (a0, a1), (b0, b1) = self.interval("a.log"), self.interval("b.log")
        self.assertTrue(a1 <= b0 or b1 <= a0, "the two runs did not overlap")

    def test_distinct_resources_still_run_in_parallel(self):
        # Deterministic: each check waits for the other's start marker, so both pass only if they overlapped.
        a_mark, b_mark = self.tmp / "a.started", self.tmp / "b.started"
        cmds = {"a": {"argv": ["{python}", "meet.py", str(a_mark), str(b_mark)], "resources": ["db-one"],
                      "timeout": 120},
                "b": {"argv": ["{python}", "meet.py", str(b_mark), str(a_mark)], "resources": ["db-two"],
                      "timeout": 120}}
        h = self.project([agent("A", ["a.txt"], ["a"], max_attempts=1), agent("B", ["b.txt"], ["b"], max_attempts=1)],
                         cmds, files={"meet.py": RENDEZVOUS})
        self.implement(h, "A", "first", {"a.txt": "a\n"})
        self.implement(h, "B", "second", {"b.txt": "b\n"})
        from harness.scheduler import Scheduler
        result = Scheduler(h, {}, log=lambda *_: None).run()
        self.assertEqual(result["outcome"], "complete", [h.executor.excerpt(r) for r in h.store.all("SELECT * FROM runs")])

    def test_contention_defers_without_spending_an_attempt(self):
        h = self.project([agent("A", ["a.txt"], ["db"], max_attempts=1)],
                         {"db": {**command("README.md"), "resources": ["test-database"]}},
                         config={"limits": {"resource_wait_seconds": 0}})
        self.implement(h, "A", "first", {"a.txt": "a\n"})
        with h.reserve(["db"], "someone-else"):
            self.assertEqual(h.verify("A"), "DEFERRED")
        self.assertEqual(h.states()["A"], "AWAITING_VERIFICATION")
        self.assertEqual(h.task("A")["attempts"], 0)
        self.assertEqual(h.verify("A"), "PASSED")

    def test_tier_widened_checks_hold_their_reservation_while_running(self):
        h = self.project([{**agent("A", ["a.txt"], []), "tier": 4, "review": True}],
                         {"gpu": {"argv": ["{python}", "holds.py", str(self.root / ".harness" / "state.db")],
                                  "resources": ["gpu"]}}, files={"holds.py": HOLDS})
        self.implement(h, "A", "first", {"a.txt": "a\n"})
        self.assertEqual(h.verify("A"), "PASSED")
        self.assertFalse(h.store.all("SELECT * FROM resource_reservations"), "released afterwards")

    def test_direct_check_runs_reserve_too(self):
        h = self.project([], {"db": {**command("README.md"), "resources": ["test-database"]}},
                         config={"limits": {"resource_wait_seconds": 0}})
        from harness.core import ResourceBusy
        with h.reserve(["db"], "holder"):
            with self.assertRaises(ResourceBusy):
                h.run_checks(["db"], {"main": self.root})
        self.assertEqual(h.run_checks(["db"], {"main": self.root})[0]["status"], "PASSED")


class IM05MigrationAndGraph(Case):
    """QA03-F04 (V1 converter keeps prerequisites) and QA03-F05 (phase graph validated on its own)."""

    def test_qa03_f04_done_cancelled_and_missing_prerequisites_block_dependents(self):
        from harness import discover
        from harness.scheduler import Scheduler
        v1 = {"master": {"tasks": [
            {"id": 1, "title": "Prior", "status": "done"},
            {"id": 3, "title": "Dropped", "status": "cancelled"},
            {"id": 2, "title": "Next", "dependencies": [1, 3, 99], "runner": "script",
             "check": [["python", "check.py", "README.md"]]},
            {"id": 4, "title": "Parent", "status": "done", "subtasks": [
                {"id": 1, "title": "Sub open", "status": "pending", "dependencies": [], "runner": "script",
                 "check": [["python", "check.py", "README.md"]]}]}]}}
        draft = discover.plan_from_v1(v1, "tasks.json")
        tasks = {t["id"]: t for t in draft["plan"]["tasks"]}
        self.assertEqual(sorted(tasks["T2"]["depends_on"]), ["T1", "T3", "T99"])
        for ref in ("T1", "T3", "T99"):
            self.assertEqual(tasks[ref]["type"], "HUMAN", ref)
        self.assertEqual(draft["missing_references"], ["T99"])
        self.assertEqual([d["id"] for d in draft["imported_as_cancelled"]], ["T3"])
        self.assertEqual([d["id"] for d in draft["imported_as_done_unverified"]], ["T1", "T4"])
        self.assertIn("T4.1", tasks, "an open subtask of a finished parent is kept")
        self.assertTrue(all(any(ref in r for r in draft["review_needed"]) for ref in ("T1", "T3", "T99")))
        h = self.project(draft["plan"]["tasks"], draft["commands"]["commands"], phases=draft["plan"]["phases"])
        result = Scheduler(h, {}, log=lambda *_: None).run()
        self.assertNotEqual(result["outcome"], "complete")
        self.assertEqual(h.states()["T2"], "PLANNED", "no dispatch before the prerequisites are resolved")
        from support import OWNER
        for row in h.store.all("SELECT id FROM approvals WHERE status='pending'"):
            h.decide(row["id"], True, OWNER)
        self.assertEqual(Scheduler(h, {}, log=lambda *_: None).run()["outcome"], "complete")

    def test_qa03_f05_phase_cycle_through_an_empty_phase_is_rejected(self):
        from harness.util import ConfigError
        for phases in (({"id": "1", "depends_on": ["2"]}, {"id": "2", "depends_on": ["1"]}),
                       ({"id": "1", "depends_on": ["1"]},),
                       ({"id": "1"}, {"id": "1", "depends_on": []})):
            with self.subTest(phases=phases):
                with self.assertRaises(ConfigError):
                    self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")}, phases=phases)
                self.tearDown()
                self.setUp()

    def test_qa03_f05_ordering_passes_through_an_empty_phase(self):
        h = self.project([agent("A", ["a.txt"], ["a"], phase="1"), agent("C", ["c.txt"], ["c"], phase="3")],
                         {"a": command("a.txt"), "c": command("c.txt")},
                         phases=({"id": "1"}, {"id": "2", "depends_on": ["1"]}, {"id": "3", "depends_on": ["2"]}))
        self.assertEqual(h.states(), {"A": "READY", "C": "PLANNED"})
