"""gate() returns a cached RELEASE_ELIGIBLE row for the SHA even after the owner adds a new required check."""
from common import *
from harness import hosted_ci
class R(Case):
    def test(self):
        sha = "ab" * 20
        snap = self.tmp / "ci.json"
        snap.write_text(json.dumps({sha: {"check_runs": [{"name": "build", "status": "completed", "conclusion": "success", "head_sha": sha}]}}))
        cfg = {"ci": {"required_hosted_checks": ["build"], "hosted_source": {"type": "file", "path": str(snap)}}}
        h = self.project([], {}, config=cfg)
        print("required=[build]:", hosted_ci.gate(h, sha)["verdict"])
        self.write_config([], {}, config={"ci": {**cfg["ci"], "required_hosted_checks": ["build", "security-scan"]}})
        h.trust(OWNER)
        g = hosted_ci.gate(h, sha)
        print("required=[build, security-scan] (scan never ran):", g["verdict"], "cached:", g["cached"])
        print("forced re-read:", hosted_ci.gate(h, sha, force=True)["verdict"])
if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
