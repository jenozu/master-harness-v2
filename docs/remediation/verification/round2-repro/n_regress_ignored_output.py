"""Regression: a check that writes a git-ignored output file (build/, .coverage, *.log ...) not in IGNORED_OK.
After the first verification the worktree has an ignored file, so revalidation/verification refuse forever."""
from common import *
from pathlib import Path

WRITER = "import pathlib, sys\npathlib.Path('build').mkdir(exist_ok=True)\npathlib.Path('build/report.txt').write_text('ok')\nprint('built')\n"

class R(Case):
    def test(self):
        h = self.project([agent("t1", ["a.txt"], ["build"])],
                         {"build": {"argv": ["{python}", "build.py"]}},
                         files={".gitignore": ".harness/\nbuild/\n", "build.py": WRITER})
        self.implement(h, "t1", "a1", {"a.txt": "ok\n"})
        print("verify #1 ->", h.verify("t1"), "| state:", h.task("t1")["state"], "|", (h.task("t1")["note"] or "")[:160])
        if h.task("t1")["state"] == "AWAITING_VERIFICATION":
            print("verify #2 ->", h.verify("t1"), "| state:", h.task("t1")["state"], "|", (h.task("t1")["note"] or "")[:160])
        print("ignored in worktree:", gitops.ignored_files(Path(h.task("t1")["worktree"])))

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
