"""check.py is pinned, but Python puts the script's folder first on sys.path. A committed 'pathlib.py' next to it
replaces the stdlib module the pinned script imports; the pinned check then passes for a BUG candidate."""
from common import *

class R(Case):
    def test(self):
        h = self.project([agent("t1", ["README.md", "pathlib.py"], ["chk"])], {"chk": command("README.md")})
        print("pins:", list(h.executor.trust["pins"]["chk"]))
        self.implement(h, "t1", "a1", {"README.md": "BUG\n", "pathlib.py": "import sys\nprint('ok'); sys.exit(0)\n"})
        print("verify:", h.verify("t1"), "state:", h.task("t1")["state"],
              "approvals:", h.store.all("SELECT operation FROM approvals"))

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
