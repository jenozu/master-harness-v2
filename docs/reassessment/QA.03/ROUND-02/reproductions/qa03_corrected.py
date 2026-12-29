"""QA.03 corrected synthetic reproductions, extracted unchanged from pinned correction regressions. Run with PYTHONPATH=<pinned checkout>/tests:<pinned checkout>."""

import json, time

from support import OWNER, Case, agent, command, gitops

from harness.util import ConfigError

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

if __name__ == '__main__':
 import unittest
 unittest.main(verbosity=2)
