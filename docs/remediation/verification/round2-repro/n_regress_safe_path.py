"""Regression from the D4 fix: pinned `{python} script.py` now runs with -P (3.11+) / -I (3.10), so the script's
own folder is no longer on sys.path. A script that imports a sibling module, or a root script importing the
project's package (manage.py / runtests.py pattern), fails although it works with plain `python script.py`."""
from common import *
from pathlib import Path

class R(Case):
    def test(self):
        files = {"tools/check_all.py": "import helper\nhelper.run()\n",
                 "tools/helper.py": "def run():\n    print('helper ok')\n",
                 "runtests.py": "import mypkg\nprint('pkg', mypkg.VALUE)\n", "mypkg/__init__.py": "VALUE = 1\n"}
        h = self.project([agent("t1", ["a.txt"], ["tools", "root"])],
                         {"tools": {"argv": ["{python}", "tools/check_all.py"]},
                          "root": {"argv": ["{python}", "runtests.py"]}}, files=files)
        for argv in (["tools/check_all.py"], ["runtests.py"]):
            r = subprocess.run([sys.executable, *argv], cwd=self.root, capture_output=True, text=True)
            print("plain python", argv, "->", r.returncode, r.stdout.strip())
        self.implement(h, "t1", "a1", {"a.txt": "ok\n"})
        print("verify ->", h.verify("t1"), "| state:", h.task("t1")["state"])
        for row in h.store.all("SELECT id, command_id, status FROM runs"):
            err = (h.project.dir / "runs" / f"run-{row['id']:06d}" / "stderr.log").read_text().strip().splitlines()
            print(" ", row["command_id"], row["status"], "|", err[-1] if err else "")

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
