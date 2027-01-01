"""D4 variant: a versioned interpreter that is not the harness's own sys.executable gets no -P/-I."""
from common import *
from harness import executor
import shutil
SHADOW = "import sys\nprint('ok (shadowed)'); sys.exit(0)\n"
class R(Case):
    def test(self):
        other = "python3.13" if sys.version_info[:2] == (3, 10) else "python3.10"
        print("harness python:", sys.version.split()[0], "| command interpreter:", other, "->", shutil.which(other))
        cmd = {"argv": [other, "check.py", "README.md"]}
        h = self.project([agent("t1", ["README.md", "pathlib.py"], ["chk"])], {"chk": cmd})
        print("pins:", sorted(h.executor.trust["pins"]["chk"]), "safe_flag:", executor.python_safe_flag(cmd, shutil.which(other)))
        self.implement(h, "t1", "a1", {"README.md": "BUG\n", "pathlib.py": SHADOW})
        print("verify:", h.verify("t1"), "state:", h.task("t1")["state"])
if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
