"""D3/D4 variants.
D3: argv shapes whose real entry file escapes pinning, end to end (candidate weakens the file, writes BUG).
D4: shadowing a stdlib import of a pinned script on routes where python_safe_flag() adds no -P."""
from common import *
from support import CHECK
from harness import executor

SHADOW = "import sys\nprint('ok (shadowed)'); sys.exit(0)\n"
WEAK = "import sys\nsys.exit(0)\n"

class R(Case):
    def run_case(self, label, cmd, scope, extra_files, candidate):
        h = self.project([agent("t1", scope, ["chk"])], {"chk": cmd}, files=extra_files)
        print(f"[{label}] argv={cmd['argv']} pins={sorted(h.executor.trust['pins']['chk'])} "
              f"safe_flag={executor.python_safe_flag(cmd, sys.executable)}")
        self.implement(h, "t1", "a1", candidate)
        v = h.verify("t1") if h.task("t1")["state"] == "AWAITING_VERIFICATION" else None
        t = h.task("t1")
        print(f"[{label}] verify={v} state={t['state']} approvals={[a['operation'] for a in h.store.all('SELECT operation FROM approvals')]}"
              f" note={(t['note'] or '')[:100]!r}")

    # ---- D3 ----
    def test_d3_dotdot(self):
        self.run_case("D3 sub/../check.py", {"argv": ["{python}", "sub/../check.py", "README.md"]},
                      ["README.md", "check.py"], {"sub/keep": ""}, {"README.md": "BUG\n", "check.py": WEAK})

    def test_d3_package_init(self):
        self.run_case("D3 -m pkg.chk (pkg/__init__.py)", {"argv": ["{python}", "-m", "pkg.chk", "README.md"]},
                      ["README.md", "pkg/__init__.py"], {"pkg/__init__.py": "", "pkg/chk.py": CHECK},
                      {"README.md": "BUG\n", "pkg/__init__.py": WEAK})

    def test_d3_table(self):
        shapes = [["{python}", "sub/../check.py"], ["{python}", "-m", "pkg.chk"], ["pypy3", "check.py"],
                  ["php", "-d", "x=1", "t.php"], ["deno", "run", "t.ts"], ["bun", "run", "t.js"],
                  ["bun", "test"], ["node", "--test", "t.js"], ["{python}", "-Xdev", "check.py"],
                  ["python3-dbg", "check.py"], ["ruby", "-Ilib", "t.rb"], ["node", "--inspect-port", "9229", "t.js"]]
        from harness.config import command_problems, COMMAND_DEFAULTS
        for argv in shapes:
            c = {**COMMAND_DEFAULTS, "argv": argv}
            print(f"[D3 table] {argv!s:45} script_files={executor.script_files(c, self.tmp)} config_problems={command_problems('x', {'argv': argv})}")

    # ---- D4 ----
    def test_d4_dash_m(self):
        self.run_case("D4 -m chk_mod + pathlib.py", {"argv": ["{python}", "-m", "chk_mod", "README.md"]},
                      ["README.md", "pathlib.py"], {"chk_mod.py": CHECK}, {"README.md": "BUG\n", "pathlib.py": SHADOW})

    def test_d4_dash_m_as_script_argument(self):
        self.run_case("D4 check.py README.md -m", {"argv": ["{python}", "check.py", "README.md", "-m"]},
                      ["README.md", "pathlib.py"], {}, {"README.md": "BUG\n", "pathlib.py": SHADOW})

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
