import sys
import threading
from pathlib import Path

from support import OWNER, Case, agent, command

from harness.adapters import ProcessAdapter
from harness.scheduler import Scheduler
from harness.util import Refused

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "examples" / "demo"))
import run_demo  # noqa: E402

# A stand-in coding-agent CLI that only uses what the packet on stdin tells it.
FAKE_AGENT = r'''
import json, pathlib, re, subprocess, sys
packet = sys.stdin.read()
if len(sys.argv) > 1:
    print("Error: usage limit reached, resets later"); sys.exit(1)
body = json.loads(re.search(r"```json\n(.*?)\n```", packet, re.S)[1])
pathlib.Path("a.txt").write_text("done\n", newline="\n")
def git(*a):
    return subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a@b", *a], check=True,
                          capture_output=True, text=True).stdout.strip()
git("add", "a.txt"); git("commit", "-qm", "work")
body.update(head_sha=git("rev-parse", "HEAD"), changed_files=["a.txt"])
pathlib.Path(".harness").mkdir(exist_ok=True)
pathlib.Path(".harness/outbox.json").write_text(json.dumps(body))
'''


class EndToEnd(Case):
    def test_multi_phase_workflow(self):
        r = run_demo.run(self.tmp / "demo" / "project", log=lambda *_: None)
        after = r["states_after_first_run"]
        self.assertEqual(after["LICENSE"], "AWAITING_APPROVAL")
        self.assertEqual(after["LICFILE"], "PLANNED")
        self.assertEqual(after["REPORT"], "COMPLETED", "independent work continued past the pending decision")
        self.assertEqual(after["CONFIG2"], "COMPLETED")
        self.assertEqual(after["CLI"], "PLANNED", "waits for the recoverable worker's task")
        self.assertEqual(r["preserved_uncommitted"], ["format.txt"])
        self.assertEqual(r["second_run"]["outcome"], "complete")
        self.assertEqual(len(r["integrated_files"]), 6)
        self.assertTrue(r["main_untouched"])
        self.assertEqual(r["history_problems"], [])
        self.assertGreaterEqual(r["metrics"]["failed_executions"], 1)
        self.assertEqual(r["metrics"]["human_decisions"], 1)


class ProcessAgents(Case):
    def run_with(self, *extra):
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")})
        script = self.tmp / "fake_agent.py"
        script.write_text(FAKE_AGENT, encoding="utf-8")
        adapter = ProcessAdapter("cli", {"argv": [sys.executable, str(script), *extra]})
        summary = Scheduler(h, {"cli": adapter}, log=lambda *_: None).run()
        return h, summary

    def test_headless_cli_agent_completes_from_the_packet_alone(self):
        h, summary = self.run_with()
        self.assertEqual(summary["outcome"], "complete", summary)

    def test_hung_agent_is_stopped_and_not_accepted(self):
        h = self.project([agent("A", ["a.txt"], ["a"], max_attempts=1)], {"a": command("a.txt")})
        script = self.tmp / "hang.py"
        script.write_text("import time; time.sleep(60)", encoding="utf-8")
        adapter = ProcessAdapter("cli", {"argv": [sys.executable, str(script)], "timeout_seconds": 1})
        Scheduler(h, {"cli": adapter}, log=lambda *_: None).run()
        self.assertEqual(h.states()["A"], "BLOCKED")

    def test_headless_cli_usage_limit_is_recognised(self):
        h, summary = self.run_with("limit")
        self.assertEqual(h.states()["A"], "READY")
        self.assertTrue(h.store.get_meta("adapter_down:cli"))


class Stress(Case):
    def test_many_workers_never_share_a_task_or_a_file(self):
        tasks = [agent(f"T{i:02d}", [f"area{i % 6}/**"], ["a"]) for i in range(18)]
        h = self.project(tasks, {"a": command("README.md")})
        errors = []

        def worker(n):
            for task in tasks:
                try:
                    h.claim(task["id"], f"w{n}")
                except Refused:
                    pass
                except Exception as e:  # anything else is a defect
                    errors.append(repr(e))
            h.store.close()

        threads = [threading.Thread(target=worker, args=(n,)) for n in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        held = h.store.all("SELECT task_id FROM claims WHERE status='active'")
        ids = [c["task_id"] for c in held]
        self.assertEqual(len(ids), len(set(ids)))
        areas = [int(i[1:]) % 6 for i in ids]
        self.assertEqual(sorted(areas), list(range(6)), "exactly one holder per shared area")
        self.assertEqual(h.store.integrity(), [])
