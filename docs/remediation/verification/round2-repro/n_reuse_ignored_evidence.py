"""D2 via evidence reuse: Executor.run's `dirty` flag ignores git-ignored files, so a run made in a checkout that
had an ignored file is recorded clean (dirty=0) and is later reused for a task whose worktree lacks that file.
Here: the owner runs `harness checks run` style h.run_checks() in the primary checkout, which has a git-ignored
local file; a SCRIPT task at the same baseline tree then reuses that evidence and is COMPLETED."""
from common import *
from pathlib import Path
class R(Case):
    def test(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["chk"]}],
                         {"chk": command("local.cfg")}, files={".gitignore": ".harness/\nlocal.cfg\n"})
        (self.root / "local.cfg").write_text("ok\n")          # ignored, never committed
        r = h.run_checks(["chk"], {"main": self.root})[0]     # what `harness checks run chk` does
        print("manual run in primary:", r["status"], "dirty recorded:", h.store.one("SELECT dirty FROM runs WHERE id=?", r["id"])["dirty"])
        self.schedule(h)
        t = h.task("S"); w = Path(t["worktree"])
        print("SCRIPT task state:", t["state"], "| worktree has local.cfg:", (w / "local.cfg").exists(),
              "| runs:", [(x["id"], x["task_id"]) for x in h.store.all("SELECT id, task_id FROM runs")],
              "| reused events:", h.store.one("SELECT COUNT(*) n FROM events WHERE kind='evidence_reused'")["n"])
        rr = subprocess.run([sys.executable, "check.py", "local.cfg"], cwd=w, capture_output=True, text=True)
        print("same check actually run in the task worktree:", rr.returncode, rr.stdout.strip())
if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
