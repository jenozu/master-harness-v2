"""Files hidden by a committed in-scope .gitignore are not 'dirty'. Checks run against the worktree that contains
them, so a commit that fails when checked out clean is VERIFIED and COMPLETED 'at its exact head'."""
from common import *
from pathlib import Path
import tempfile

class R(Case):
    def test(self):
        cmds = {"chk": command("src/needed.txt")}  # passes only if src/needed.txt exists and has no BUG
        h = self.project([agent("t1", ["src/**"], ["chk"])], cmds, files={"src/keep.txt": "x\n"})
        claim = h.claim("t1", "a1"); h.renew("t1", "a1")
        w = Path(claim["worktree"])
        (w / "src/.gitignore").write_text("needed.txt\n")
        (w / "src/needed.txt").write_text("ok\n")        # untracked, ignored -> never committed
        gitops.git(w, "add", "src/.gitignore"); gitops.git(w, *gitops.IDENTITY, "commit", "-qm", "t1")
        print("dirty_files seen by harness:", gitops.dirty_files(w))
        h.submit(h.template("t1"))
        h.verify("t1") if h.task("t1")["state"] == "AWAITING_VERIFICATION" else None
        t = h.task("t1")
        print("state:", t["state"], "head:", t["head_sha"][:12])
        clean = Path(tempfile.mkdtemp(prefix="clean-"))
        subprocess.run(["git", "clone", "-q", str(self.root), str(clean)], check=True)
        subprocess.run(["git", "-C", str(clean), "checkout", "-q", t["head_sha"]], check=True)
        r = subprocess.run([sys.executable, "check.py", "src/needed.txt"], cwd=clean, capture_output=True, text=True)
        print("same check on clean checkout of the accepted head: exit", r.returncode, r.stdout.strip())

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
