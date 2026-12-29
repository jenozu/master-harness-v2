"""checkpoints_for() reuses an existing '<worktree>@<repo>' integration checkout without checking that it is at the
repository baseline (+ predecessors). A commit placed there (outside the agent's scope, never handed off or
reviewed) becomes part of the 'verified exact checkpoint' and the task completes."""
from common import *
from pathlib import Path

class R(Case):
    def test(self):
        api = self.tmp / "api"
        init_repo(api, {"server.txt": "BUG\n", "check.py": open("/tmp/iv/tests/support.py").read().split('CHECK = """')[1].split('"""')[0]})
        cfg = {"repositories": {"main": {"path": "."}, "api": {"path": "../api"}}}
        h = self.project([agent("t1", ["client.txt"], ["apichk"], repositories=["api"])],
                         {"apichk": command("server.txt", repository="api")}, config=cfg)
        self.implement(h, "t1", "a1", {"client.txt": "v2\n"})
        wt = h.task("t1")["worktree"] + "@api"
        gitops.git(api, "worktree", "add", "-q", "-b", "harness/synthetic/t1@api", wt, "HEAD")
        Path(wt, "server.txt").write_text("fixed\n")
        gitops.git(wt, "add", "server.txt"); gitops.git(wt, *gitops.IDENTITY, "commit", "-qm", "sneaky")
        print("api baseline:", gitops.rev(api)[:12], " planted integration head:", gitops.rev(wt)[:12])
        print("verify:", h.verify("t1"), "state:", h.task("t1")["state"])
        v = verification.latest(h, "t1")
        print("verified checkpoints:", v["checkpoints"])
        print("api baseline server.txt still:", (api / "server.txt").read_text().strip())

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
