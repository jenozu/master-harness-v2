import json
import subprocess
import sys
import threading
from pathlib import Path

from support import Case, agent, command

from harness.util import Refused, globs_overlap

RACER = """import sys, time
sys.path.insert(0, sys.argv[1])
from harness.core import Harness
from harness.util import Refused
h = Harness(sys.argv[2])
while time.time() < float(sys.argv[5]):
    time.sleep(0.01)
try:
    h.claim(sys.argv[3], sys.argv[4])
    print("won")
except Refused as e:
    print("lost", e)
"""


class Concurrency(Case):
    def base(self, **config):
        return self.project(
            [agent("A", ["src/a.py"], ["a"]), agent("B", ["src/b.py"], ["b"]),
             agent("C", ["src/**"], ["a"]), agent("D", ["docs/d.md"], ["a"], resources=["port:8000"]),
             agent("E", ["docs/e.md"], ["a"], resources=["port:8000"])],
            {"a": command("src/a.py"), "b": command("src/b.py")}, config=config or None)

    def test_two_processes_racing_for_one_task_only_one_wins(self):
        import time
        self.base()
        script = self.tmp / "race.py"
        script.write_text(RACER, encoding="utf-8")
        repo = str(Path(__file__).resolve().parent.parent)
        start = str(time.time() + 1.5)
        procs = [subprocess.Popen([sys.executable, str(script), repo, str(self.root), "A", f"w{i}", start],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for i in range(6)]
        out = []
        for p in procs:
            stdout, stderr = p.communicate(timeout=120)
            self.assertEqual(p.returncode, 0, stderr)
            out.append(stdout.split()[0])
        self.assertEqual(sorted(out), ["lost"] * 5 + ["won"], out)
        h = self.open()
        self.assertEqual(h.store.one("SELECT COUNT(*) n FROM claims")["n"], 1)

    def test_independent_tasks_claimed_independently_in_isolated_worktrees(self):
        h = self.base()
        a, b = h.claim("A", "one"), h.claim("B", "two")
        self.assertNotEqual(a["worktree"], b["worktree"])
        self.assertNotEqual(a["branch"], b["branch"])
        self.assertNotEqual(Path(a["worktree"]), self.root)

    def test_overlapping_scopes_and_shared_resources_refused(self):
        h = self.base()
        h.claim("A", "one")
        with self.assertRaisesRegex(Refused, "held by task A"):
            h.claim("C", "two")
        h.claim("D", "three")
        with self.assertRaisesRegex(Refused, "port:8000"):
            h.claim("E", "four")

    def test_named_shared_resource_serialises_disjoint_tasks(self):
        h = self.project([agent("A", ["db/migrations/1.sql"], ["a"]), agent("B", ["db/migrations/2.sql"], ["a"])],
                         {"a": command("README.md")},
                         config={"shared_resources": {"schema": ["db/migrations/**"]}})
        h.claim("A", "one")
        with self.assertRaisesRegex(Refused, "schema"):
            h.claim("B", "two")

    def test_expired_claim_is_not_reassigned_until_worker_confirmed_stopped(self):
        h = self.base()
        claim = h.claim("A", "one", lease=-1)
        dirty = Path(claim["worktree"]) / "src"
        dirty.mkdir(exist_ok=True)
        (dirty / "a.py").write_text("half done")
        self.assertEqual(h.reconcile()["stale_claims"], ["A"])
        with self.assertRaises(Refused):
            h.claim("A", "two")
        with self.assertRaisesRegex(Refused, "may still be running"):
            h.recover("A")
        self.assertEqual(h.recover("A", confirm_stopped=True), ["src/a.py"])
        again = h.claim("A", "two")
        self.assertEqual(again["generation"], claim["generation"] + 1)
        self.assertEqual((dirty / "a.py").read_text(), "half done")

    def test_stale_agent_cannot_publish_over_a_newer_assignment(self):
        h = self.base()
        stale = self.implement(h, "A", "one", {"src/a.py": "old\n"}, submit=False)
        h.release("A", "one")
        h.claim("A", "two")
        with self.assertRaisesRegex(Refused, "stale or released"):
            h.submit(stale)
        self.assertEqual(h.task("A")["state"], "CLAIMED")
        self.assertEqual(h.store.one("SELECT accepted FROM handoffs")["accepted"], 0)

    def test_concurrent_state_updates_keep_database_and_history_sound(self):
        h = self.base()

        def hammer(n):
            for i in range(40):
                h.store.event("noise", actor=f"t{n}", i=i)
                h.store.set_meta(f"k{n}", i)
            h.store.close()

        threads = [threading.Thread(target=hammer, args=(n,)) for n in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(h.store.integrity(), [])
        self.assertEqual(h.store.one("SELECT COUNT(*) n FROM events WHERE kind='noise'")["n"], 320)

    def test_history_and_evidence_cannot_be_rewritten(self):
        h = self.base()
        with self.assertRaises(Exception):
            h.store.conn.execute("DELETE FROM events")
        with self.assertRaises(Exception):
            h.store.conn.execute("UPDATE events SET actor='x'")

    def test_glob_overlap(self):
        for a, b in [("src/**", "src/a.py"), ("src/*.py", "src/a*"), ("**/x.json", "a/b/x.json"), ("A.py", "a.py")]:
            self.assertTrue(globs_overlap(a, b), (a, b))
        for a, b in [("src/a.py", "src/b.py"), ("src/*.py", "src/*.md"), ("web/**", "api/**"), ("*.py", "a/b.py")]:
            self.assertFalse(globs_overlap(a, b), (a, b))
