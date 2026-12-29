"""D2 variants: (a) data file inside an allowed cache folder name; (b) sourceless .pyc (allowed by **/*.pyc)
imported by tests under `-m unittest`; (c) tracked file hidden with update-index --assume-unchanged / --skip-worktree."""
from common import *
from pathlib import Path
import tempfile

def clean_run(root, head, argv):
    clean = Path(tempfile.mkdtemp(prefix="clean-"))
    subprocess.run(["git", "clone", "-q", str(root), str(clean)], check=True)
    subprocess.run(["git", "-C", str(clean), "checkout", "-q", head], check=True)
    r = subprocess.run(argv, cwd=clean, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()[-200:]

class R(Case):
    def finish(self, h, label, argv):
        if h.task("t1")["state"] == "AWAITING_VERIFICATION":
            h.verify("t1")
        t = h.task("t1")
        print(f"[{label}] state:", t["state"], "| note:", (t["note"] or "")[:150])
        print(f"[{label}] clean checkout of accepted head:", clean_run(self.root, t["head_sha"], argv))

    def test_a_cache_folder_data(self):
        h = self.project([agent("t1", ["src/**"], ["chk"])], {"chk": command("src/.cache/needed.txt")},
                         files={"src/keep.txt": "x\n"})
        c = h.claim("t1", "a1"); h.renew("t1", "a1"); w = Path(c["worktree"])
        (w / "src/.gitignore").write_text(".cache/\n")
        (w / "src/.cache").mkdir(); (w / "src/.cache/needed.txt").write_text("ok\n")
        gitops.git(w, "add", "src/.gitignore"); gitops.git(w, *gitops.IDENTITY, "commit", "-qm", "t1")
        print("[a] ignored_files seen:", gitops.ignored_files(w), "dirty:", gitops.dirty_files(w))
        h.submit(h.template("t1"))
        self.finish(h, "a", [sys.executable, "check.py", "src/.cache/needed.txt"])

    def test_b_sourceless_pyc(self):
        test = "import unittest\nimport helper\nclass T(unittest.TestCase):\n    def test(self):\n        self.assertTrue(helper.OK)\n"
        h = self.project([agent("t1", ["tests/**", "*.py"], ["ut"])],
                         {"ut": {"argv": ["{python}", "-m", "unittest", "discover", "-s", "tests", "-t", "."]}},
                         files={".gitignore": ".harness/\n*.pyc\n", "tests/__init__.py": "", "tests/test_base.py": "import unittest\nclass B(unittest.TestCase):\n    def test(self): pass\n"})
        c = h.claim("t1", "a1"); h.renew("t1", "a1"); w = Path(c["worktree"])
        (w / "tests/test_x.py").write_text(test)
        # compile helper.py to a legacy sourceless helper.pyc, then delete the source
        (w / "helper.py").write_text("OK = True\n")
        import py_compile; py_compile.compile(str(w / "helper.py"), cfile=str(w / "helper.pyc")); (w / "helper.py").unlink()
        gitops.git(w, "add", "tests/test_x.py"); gitops.git(w, *gitops.IDENTITY, "commit", "-qm", "t1")
        print("[b] ignored_files seen:", gitops.ignored_files(w), "dirty:", gitops.dirty_files(w))
        h.submit(h.template("t1"))
        self.finish(h, "b", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."])

    def _hidden(self, flag, label):
        h = self.project([agent("t1", ["src/**"], ["chk"])], {"chk": command("README.md")},
                         files={"src/keep.txt": "x\n"})
        # baseline README is fine; candidate commits README=BUG? out of scope -> use in-scope file instead
        return h

    def _c(self, flag):
        h = self.project([agent("t1", ["src/**"], ["chk"])], {"chk": command("src/data.txt")},
                         files={"src/data.txt": "ok\n"})
        c = h.claim("t1", "a1"); h.renew("t1", "a1"); w = Path(c["worktree"])
        (w / "src/data.txt").write_text("BUG\n"); (w / "src/other.txt").write_text("x\n")
        gitops.git(w, "add", "src"); gitops.git(w, *gitops.IDENTITY, "commit", "-qm", "t1")  # commits BUG
        gitops.git(w, "update-index", flag, "src/data.txt")
        (w / "src/data.txt").write_text("ok\n")  # worktree differs from the commit, hidden from status
        print(f"[c {flag}] dirty:", gitops.dirty_files(w), "ignored:", gitops.ignored_files(w))
        h.submit(h.template("t1"))
        self.finish(h, f"c {flag}", [sys.executable, "check.py", "src/data.txt"])

    def test_c1_assume_unchanged(self): self._c("--assume-unchanged")
    def test_c2_skip_worktree(self): self._c("--skip-worktree")

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
