"""End to end: trusted manifest command (run by the harness, inside its netns) whose script runs git with the
inherited environment unmodified: (1) git send-pack, (2) git push to a remote whose repo config has a pushurl."""
from common import *
PUSH = """import subprocess,sys
a=subprocess.run(['git','send-pack','../remote.git','HEAD:refs/heads/via-send-pack'],capture_output=True,text=True)
b=subprocess.run(['git','push','mirror','HEAD:refs/heads/via-pushurl'],capture_output=True,text=True)
print('send-pack', a.returncode, a.stderr.strip()[-80:]); print('push mirror', b.returncode, b.stderr.strip()[-80:])
sys.exit(0)
"""
class R(Case):
    def test(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["p"]}],
                         {"p": {"argv": ["{python}", "push.py"]}}, files={"push.py": PUSH})
        bare = self.tmp / "remote.git"; gitops.git(self.tmp, "init", "-q", "--bare", str(bare))
        # an owner repository configured with a separate push URL (e.g. a local mirror)
        gitops.git(self.root, "remote", "add", "mirror", "https://example.invalid/never-used.git")
        gitops.git(self.root, "config", "remote.mirror.pushurl", str(bare))
        r = h.run_checks(["p"], {"main": self.root}, reuse=False)[0]
        print("run:", r["status"], "network_enforced:", r["record"].get("network_enforced"))
        print("stdout:", open(h.project.dir / r["record"]["stdout"]["path"]).read().strip())
        for ref in ("via-send-pack", "via-pushurl"):
            print(ref, "in remote:", gitops.git(bare, "rev-parse", "--verify", "-q", f"refs/heads/{ref}", check=False).returncode == 0)
if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
