"""script_files() stops at the first non-option argument, so an option that takes a value hides the script
(`{python} -W ignore check.py`), and `-m module` / interpreters with a version suffix are never pinned.
A candidate can then weaken check.py: no pin, no protected-change gate, task COMPLETED."""
from common import *
from harness.executor import script_files

WEAK = "import sys; sys.exit(0)\n"

class R(Case):
    def run_case(self, argv, label):
        cmds = {"chk": {"argv": argv}}
        h = self.project([agent("t1", ["check.py", "README.md", "chk_mod.py"], ["chk"])], cmds,
                         files={"chk_mod.py": open("/tmp/iv/tests/support.py").read().split('CHECK = """')[1].split('"""')[0]})
        print(f"[{label}] argv={argv} script_files={script_files(h.project.commands['chk'])} "
              f"pins={h.executor.trust['pins']['chk']}")
        self.implement(h, "t1", "a1", {"check.py": WEAK, "chk_mod.py": WEAK, "README.md": "BUG\n"})
        if h.task("t1")["state"] == "AWAITING_VERIFICATION":
            h.verify("t1")
        t = h.task("t1")
        print(f"[{label}] final state: {t['state']}  note: {t['note'][:80]!r}")
        print(f"[{label}] approvals requested:", h.store.all("SELECT operation,status FROM approvals"))

    def test_a_option_with_value(self):
        self.run_case(["{python}", "-W", "ignore", "check.py", "README.md"], "-W ignore")

    def test_b_module(self):
        self.run_case(["{python}", "-m", "chk_mod", "README.md"], "-m repo module")

    def test_c_versioned_interpreter(self):
        self.run_case(["python3.13", "check.py", "README.md"], "python3.13")

    def test_d_control(self):
        self.run_case(["{python}", "check.py", "README.md"], "control")

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
