"""End-to-end: a trusted manifest command run by the harness pushes a branch to a local repository."""
from common import *
PUSH = "import subprocess,sys\nr=subprocess.run(['git','push','sub/../../remote.git','HEAD:refs/heads/agent-branch'])\nsys.exit(0)\n"
class R(Case):
    def test(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["p"]}],
                         {"p": {"argv": ["{python}", "push.py"]}}, files={"push.py": PUSH, "sub/keep": ""})
        bare = self.tmp / "remote.git"; gitops.git(self.tmp, "init", "-q", "--bare", str(bare))
        r = h.run_checks(["p"], {"main": self.root}, reuse=False)[0]
        print("run:", r["status"], "| stderr:", open(h.project.dir / r["record"]["stderr"]["path"]).read().strip())
        print("agent-branch in remote:", gitops.git(bare, "rev-parse", "--verify", "-q", "refs/heads/agent-branch", check=False).returncode == 0)
if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
