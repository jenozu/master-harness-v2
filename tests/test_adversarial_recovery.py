"""Adversarial regressions for concurrency, leases, recovery and provider continuation (COR-02, COR-06, COR-11)."""
import subprocess
import sys
import time
from pathlib import Path

from support import Case, agent, command, gitops

from harness.adapters import MockAdapter
from harness.core import Harness
from harness.scheduler import Scheduler
from harness.util import Refused

REPO = Path(__file__).resolve().parent.parent
RACE = """import sys, time
sys.path.insert(0, sys.argv[1])
from harness.core import Harness
from harness.util import Refused
h = Harness(sys.argv[2])
while time.time() < float(sys.argv[5]):
    time.sleep(0.001)
try:
    h.claim(sys.argv[3], sys.argv[4]); print("won")
except Refused as e:
    print("refused", e)
"""


class Races(Case):
    def spawn_all(self, jobs):
        script = self.tmp / "race.py"
        script.write_text(RACE, encoding="utf-8")
        start = time.time() + 3
        procs = [subprocess.Popen([sys.executable, str(script), str(REPO), str(self.root), tid, who, str(start)],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for tid, who in jobs]
        return [p.communicate(timeout=180) for p in procs]

    def test_twenty_processes_race_for_one_task_and_exactly_one_wins(self):
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        h.close()
        outs = self.spawn_all([("A", f"agent-{i}") for i in range(20)])
        won = [o for o, _ in outs if o.startswith("won")]
        self.assertEqual(len(won), 1, [e for _, e in outs if e][:3])
        h = self.open()
        self.assertEqual(h.store.one("SELECT COUNT(*) n FROM claims WHERE task_id='A'")["n"], 1)

    def test_disjoint_tasks_claimed_by_parallel_processes_get_separate_worktrees(self):
        tasks = [agent(f"T{i}", [f"t{i}.txt"], ["a"]) for i in range(6)]
        h = self.project(tasks, {"a": command("README.md")})
        h.close()
        outs = self.spawn_all([(f"T{i}", f"agent-{i}") for i in range(6)])
        self.assertEqual(sum(o.startswith("won") for o, _ in outs), 6, [e for _, e in outs if e][:3])
        h = self.open()
        trees = {c["worktree"] for c in h.store.all("SELECT worktree FROM claims")}
        self.assertEqual(len(trees), 6)
        for t in trees:
            self.assertTrue((Path(t) / ".git").exists())


class Leases(Case):
    def test_expired_lease_of_a_live_worker_is_never_reassigned(self):
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        worker = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        self.addCleanup(worker.kill)
        h.claim("A", "agent-1")
        h.renew("A", "agent-1", pid=worker.pid)
        with h.store.tx() as c:
            c.execute("UPDATE claims SET expires_at='2000-01-01T00:00:00+00:00'")
        summary = h.reconcile()
        self.assertEqual(summary["stale_claims"], ["A"])
        with self.assertRaisesRegex(Refused, "already claimed"):
            h.claim("A", "agent-2")
        with self.assertRaisesRegex(Refused, "may still be running"):
            h.recover("A")
        worker.kill()
        worker.wait()
        h.reconcile()
        self.assertEqual(h.states()["A"], "READY")
        self.assertEqual(h.claim("A", "agent-2")["generation"], 2)

    def test_a_reused_pid_does_not_keep_a_dead_workers_claim(self):
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        h.claim("A", "agent-1")
        import os
        h.renew("A", "agent-1", pid=os.getpid())  # a live pid ...
        with h.store.tx() as c:  # ... that belongs to a different process than the one recorded
            c.execute("UPDATE claims SET pid_start='not-the-original-start'")
        summary = h.reconcile()
        self.assertIn("A", summary["recovered"])
        self.assertEqual(h.states()["A"], "READY")

    def test_scheduler_identity_is_fenced_by_start_time(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["a"]}], {"a": command("README.md")})
        import os
        h.store.set_meta("scheduler_pid", {"pid": os.getppid(), "start": "stale-start"})
        summary = Scheduler(h, {}, log=lambda *_: None).run()
        self.assertEqual(summary["outcome"], "complete", "a reused scheduler pid does not block a restart")


class Progress(Case):
    def test_a_failing_task_does_not_stop_unrelated_work(self):
        h = self.project([agent("A", ["a.txt"], ["a"], max_attempts=2), agent("B", ["b.txt"], ["b"]),
                          agent("C", ["c.txt"], ["c"], depends_on=["B"])],
                         {"a": command("a.txt"), "b": command("b.txt"), "c": command("c.txt")})
        summary, mock = self.schedule(h, {"A": [{"writes": {"a.txt": "BUG\n"}}]})
        self.assertEqual(h.states(), {"A": "BLOCKED", "B": "COMPLETED", "C": "COMPLETED"})
        self.assertEqual(sum(1 for t, _, _ in mock.calls if t == "A"), 2, "retried within its limit only")

    def test_restart_repeats_no_valid_work(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["a"]},
                          agent("A", ["a.txt"], ["a2"], depends_on=["S"])],
                         {"a": command("README.md"), "a2": command("a.txt")})
        self.schedule(h)
        runs = h.store.one("SELECT COUNT(*) n FROM runs")["n"]
        h.close()
        h2 = self.open()
        h2.reconcile()
        summary, mock = self.schedule(h2)
        self.assertEqual(summary["outcome"], "complete")
        self.assertEqual(h2.store.one("SELECT COUNT(*) n FROM runs")["n"], runs)
        self.assertEqual(mock.calls, [])

    def test_a_worktree_at_a_foreign_commit_is_quarantined(self):
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        claim = h.claim("A", "agent-1")
        h.release("A", "agent-1")
        work = Path(claim["worktree"])
        gitops.git(self.root, "checkout", "-q", "--orphan", "elsewhere")
        gitops.git(self.root, *gitops.IDENTITY, "commit", "-qm", "unrelated root")
        foreign = gitops.rev(self.root)
        gitops.git(self.root, "checkout", "-q", "main")
        gitops.git(work, "reset", "-q", "--hard", foreign)  # someone rewrote the reserved branch
        with self.assertRaisesRegex(Refused, "not the reserved checkpoint"):
            h.claim("A", "agent-2")
        self.assertEqual(h.states()["A"], "BLOCKED")
        self.assertEqual(h.store.one("SELECT kind FROM quarantine")["kind"], "worktree")
        self.assertEqual(gitops.rev(work), foreign, "quarantined worktree left untouched")


class ProviderContinuation(Case):
    def test_claude_exhausted_then_codex_resumes_from_persisted_state_alone(self):
        h = self.project([agent("A", ["a.txt"], ["a"]), agent("B", ["b.txt"], ["b"], depends_on=["A"])],
                         {"a": command("a.txt"), "b": command("b.txt")})
        claude = MockAdapter("claude", script={"A": [{"outcome": "usage_limit", "writes": {"a.txt": "partial\n"}}]})
        Scheduler(h, {"claude": claude}, log=lambda *_: None).run()
        self.assertEqual(h.states()["A"], "READY")
        self.assertTrue(h.store.get_meta("adapter_down:claude"))
        worktree = Path(h.task("A")["worktree"])
        self.assertEqual((worktree / "a.txt").read_text(), "partial\n", "uncommitted work preserved")
        h.close()
        # A new process, new objects, no conversation history: only .harness/state.db and the worktree.
        fresh = Harness(self.root)
        self._open.append(fresh)
        codex = MockAdapter("codex")
        summary = Scheduler(fresh, {"claude": MockAdapter("claude"), "codex": codex}, log=lambda *_: None).run()
        self.assertEqual(summary["outcome"], "complete")
        self.assertEqual([t for t, _, _ in codex.calls], ["A", "B"])
        agents = [r["agent_id"] for r in fresh.store.all("SELECT agent_id FROM handoffs WHERE accepted=1")]
        self.assertTrue(all(a.startswith("codex") for a in agents), agents)
        self.assertEqual(fresh.task("A")["generation"], 2)
        packet = next((fresh.project.dir / "packets").glob("A-g2*")).read_text()
        self.assertIn("usage limit", packet.lower())


class Continuation(Case):
    """Spec section 18: an oversized task checkpoints and continues instead of failing or starting over."""

    def test_continuation_keeps_progress_and_requires_new_commits(self):
        h = self.project([agent("A", ["a.txt", "b.txt"], ["a"])], {"a": command("a.txt", "b.txt")})
        body = self.implement(h, "A", "claude-1", {"a.txt": "part one\n"}, submit=False)
        with self.assertRaisesRegex(Refused, "recovery_instructions"):
            h.submit({**body, "status": "continue"})
        h.submit({**body, "status": "continue", "recovery_instructions": "write b.txt next"})
        self.assertEqual(h.states()["A"], "READY")
        self.assertEqual(h.task("A")["attempts"], 0, "a continuation is not a failed attempt")
        claim = h.claim("A", "codex-1")
        self.assertEqual(claim["worktree"], body["worktree"])
        from harness import context
        self.assertIn("write b.txt next", context.build(h, "A").read_text())
        same = h.template("A")
        with self.assertRaisesRegex(Refused, "no new commits"):
            h.submit({**same, "status": "continue", "recovery_instructions": "again"})
        self.implement(h, "A", "codex-1", {"b.txt": "part two\n"})
        h.verify("A")
        self.assertEqual(h.states()["A"], "COMPLETED")
