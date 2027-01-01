"""IM.08: a newer failure withdraws an older pass, and historical acceptance is not current verification.

Mirrors the Windows acceptance trial: a SCRIPT task, an AGENT task whose candidate is never merged by the
harness, and a main checkout that still holds the stub.
"""
import contextlib
import io
import json
from unittest import mock

from support import Case, agent, gitops

from harness import cli, incremental, report, verification

HELLO = ('from pathlib import Path\n'
         'raise SystemExit(0 if Path("hello.txt").read_text().strip() == "hello" else 1)\n')
# Fails while the marker file named by argv[1] exists: same committed inputs, different outcome.
GREET = ('import os, runpy, sys\n'
         'greet = runpy.run_path("greet.py")["greet"]\n'
         'ok = greet("Ada") == "Hello, Ada!" and greet("Lin") == "Hello, Lin!"\n'
         'raise SystemExit(0 if ok and not os.path.exists(sys.argv[1]) else 1)\n')
STUB = 'def greet(name):\n    return ""\n'
GOOD = 'def greet(name):\n    return f"Hello, {name}!"\n'
BOTH = ["check-hello", "check-greet"]


class Supersession(Case):
    def trial(self, greet=GOOD, greet_task=None):
        self.marker = self.tmp / "fail-now"
        commands = {"check-hello": {"argv": ["{python}", "check_hello.py"]},
                    "check-greet": {"argv": ["{python}", "check_greet.py", str(self.marker)]}}
        tasks = [{"id": "CHECK", "phase": "1", "type": "SCRIPT", "title": "hello", "verify": ["check-hello"]},
                 agent("GREET", ["greet.py"], ["check-greet"], **(greet_task or {}))]
        return self.project(tasks, commands, files={"hello.txt": "hello\n", "check_hello.py": HELLO,
                                                    "check_greet.py": GREET, "greet.py": greet})

    def main(self):
        return {"main": self.root}

    def verify_main(self, h, names=BOTH):
        return h.run_checks(names, self.main(), checkout="verification")

    def decisions(self, h, names=BOTH, exact=False):
        return {d["command"]: d for d in incremental.plan(h, names, self.main(), exact=exact)["decisions"]}

    def commit_greet(self, text):
        (self.root / "greet.py").write_text(text, encoding="utf-8", newline="\n")
        gitops.git(self.root, "add", "--", "greet.py")
        gitops.git(self.root, *gitops.IDENTITY, "commit", "-qm", "greet")

    def status_of(self, h, run_id):
        row = h.store.one("SELECT * FROM runs WHERE id=?", run_id)
        self.assertTrue(h.executor.untampered(row) and h.executor.logs_intact(row), "history is preserved")
        return row["status"]

    def test_committed_change_that_breaks_the_check_invalidates_the_pass(self):
        h = self.trial()
        _, first = self.verify_main(h)
        self.commit_greet(STUB)
        d = self.decisions(h)["check-greet"]
        self.assertEqual(d["decision"], "run")
        self.assertIn("greet.py", d["reasons"][0])
        _, again = self.verify_main(h)
        self.assertEqual((again["status"], again["reused"]), ("FAILED", False))
        self.assertEqual(self.status_of(h, first["id"]), "PASSED")

    def test_newer_failure_on_the_same_inputs_supersedes_the_pass_until_a_fresh_pass(self):
        h = self.trial()
        hello, old = self.verify_main(h)
        self.marker.write_text("x")
        failed = h.run_checks(["check-greet"], self.main(), reuse=False)[0]  # what `checks run` does
        self.assertEqual(failed["status"], "FAILED")
        self.assertEqual(failed["key"], old["key"])

        for _ in range(2):  # replanning does not bring the old pass back; the unrelated check is still reused
            plan = self.decisions(h)
            self.assertEqual(plan["check-greet"]["decision"], "run")
            self.assertIn(f"run-{failed['id']:06d} FAILED", plan["check-greet"]["reasons"][0])
            self.assertEqual((plan["check-hello"]["decision"], plan["check-hello"]["prior_run"]),
                             ("reuse", hello["id"]))
        hello_again, still = self.verify_main(h)  # the executor agrees with the planner
        self.assertTrue(hello_again["reused"])
        self.assertEqual((still["status"], still["reused"]), ("FAILED", False))
        self.assertEqual(self.decisions(h)["check-greet"]["decision"], "run")

        self.marker.unlink()
        _, fresh = self.verify_main(h)
        self.assertEqual((fresh["status"], fresh["reused"]), ("PASSED", False))
        self.assertEqual(self.decisions(h)["check-greet"]["prior_run"], fresh["id"])
        _, reused = self.verify_main(h)
        self.assertEqual((reused["id"], reused["reused"]), (fresh["id"], True))
        self.assertEqual([self.status_of(h, r["id"]) for r in (old, failed, still, fresh)],
                         ["PASSED", "FAILED", "FAILED", "PASSED"])

    def test_which_outcomes_withdraw_a_pass(self):
        h = self.trial()
        _, old = self.verify_main(h)
        for status, expected in (("INFRA_ERROR", "reuse"), ("CANCELLED", "reuse"), ("TIMEOUT", "run")):
            with mock.patch.object(h.executor, "_spawn", return_value=(status, None, status)):
                h.run_checks(["check-greet"], self.main(), reuse=False)
            self.assertEqual(self.decisions(h)["check-greet"]["decision"], expected, status)

    def test_uncommitted_changes_are_not_planned_as_reuse_and_their_failures_do_not_count(self):
        h = self.trial()
        _, old = self.verify_main(h)
        (self.root / "greet.py").write_text(STUB, encoding="utf-8", newline="\n")
        d = self.decisions(h)["check-greet"]
        self.assertEqual(d["decision"], "run")
        self.assertIn("uncommitted changes: greet.py", d["reasons"][0])
        self.assertEqual(h.run_checks(["check-greet"], self.main())[0]["status"], "FAILED")
        gitops.git(self.root, "checkout", "--", "greet.py")
        d = self.decisions(h)["check-greet"]
        self.assertEqual((d["decision"], d["prior_run"]), ("reuse", old["id"]))

    def test_a_failure_in_one_evidence_scope_withdraws_a_pass_in_the_other(self):
        h = self.trial()
        scoped = self.verify_main(h, ["check-greet"])[0]
        exact = h.run_checks(["check-greet"], self.main(), exact=True, checkout="verification")[0]
        self.assertNotEqual(scoped["key"], exact["key"])
        for failing, other in ((True, False), (False, True)):
            self.marker.write_text("x")
            h.run_checks(["check-greet"], self.main(), exact=failing, reuse=False)
            self.assertEqual(self.decisions(h, ["check-greet"], exact=other)["check-greet"]["decision"], "run")
            self.marker.unlink()
            h.run_checks(["check-greet"], self.main(), exact=other, reuse=False, checkout="verification")

    def test_pending_acceptance_is_re_verified_after_a_newer_failure(self):
        h = self.trial(greet=STUB, greet_task={"approvals": ["release"]})
        self.implement(h, "GREET", "agent-1", {"greet.py": GOOD})
        self.assertEqual(h.verify("GREET"), "PASSED")
        self.assertEqual(h.states()["GREET"], "AWAITING_APPROVAL")
        candidate = h.checkpoints_for("GREET", create=False)
        self.marker.write_text("x")
        h.run_checks(["check-greet"], candidate, reuse=False)
        self.assertTrue(any("superseded" in p for p in verification.revalidate(h, "GREET")))
        self.assertEqual(h.finalize("GREET"), "AWAITING_VERIFICATION")
        self.marker.unlink()
        self.assertEqual(h.verify("GREET"), "PASSED")
        self.assertEqual(h.last_metrics["checks_executed"], 1)
        self.assertEqual(verification.revalidate(h, "GREET"), [])

    def test_accepted_task_is_not_reported_as_verified_for_a_checkout_it_does_not_cover(self):
        h = self.trial(greet=STUB)
        h.promote()
        h.execute_script("CHECK")
        self.implement(h, "GREET", "agent-1", {"greet.py": GOOD})
        self.assertEqual(h.verify("GREET"), "PASSED")
        self.assertEqual(h.states()["GREET"], "COMPLETED")
        passed = h.store.one("SELECT id FROM runs WHERE command_id='check-greet' AND status='PASSED'")["id"]
        failed = h.run_checks(["check-greet"], self.main(), reuse=False)[0]  # main still holds the stub
        self.assertEqual(failed["status"], "FAILED")

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cli.main(["checks", "plan", "GREET", "-C", str(self.root)])
        shown = json.loads(out.getvalue())
        self.assertEqual(shown["evaluated"]["checkout"], "current repository checkout")
        self.assertEqual(shown["evaluated"]["checkpoints"]["main"], gitops.rev(self.root))
        self.assertEqual((shown["incremental"]["to_reuse"], shown["incremental"]["to_run"]), (0, 1))
        self.assertIn(f"run-{failed['id']:06d} FAILED", shown["incremental"]["decisions"][0]["reasons"][0])
        self.assertEqual(shown["accepted"]["commit"], h.task("GREET")["head_sha"])
        self.assertEqual(shown["accepted"]["runs"], [passed])
        self.assertFalse(shown["accepted"]["in_current_checkout"])

        status = report.status(h)
        self.assertEqual(status["verified_completion"], {"completed": 2, "total": 2}, "history is unchanged")
        self.assertEqual(status["accepted_but_unproven_now"], ["GREET"])

        # The owner brings the accepted commit into main: its evidence applies again, without a re-run.
        gitops.git(self.root, "merge", "-q", "--ff-only", h.task("GREET")["head_sha"])
        plan = incremental.task_plan(h, "GREET")
        self.assertTrue(plan["accepted"]["in_current_checkout"])
        self.assertEqual(plan["incremental"]["decisions"][0]["prior_run"], passed)
        self.assertEqual(plan["incremental"]["to_reuse"], 1)
        self.assertNotIn("GREET", report.status(h)["accepted_but_unproven_now"])
        self.assertEqual(self.status_of(h, failed["id"]), "FAILED")
