"""hosted_ci: a check run with no head_sha counts as 'this SHA', and FileSource falls back to the whole file when
the SHA is not a key. A snapshot written for one commit therefore makes ANY commit RELEASE_ELIGIBLE."""
from common import *
from harness import hosted_ci

class R(Case):
    def test(self):
        snap = self.tmp / "ci.json"
        snap.write_text(json.dumps({"check_runs": [{"name": "build", "status": "completed", "conclusion": "success"}]}))
        cfg = {"ci": {"required_hosted_checks": ["build"], "hosted_source": {"type": "file", "path": str(snap)}}}
        h = self.project([agent("t1", ["a.txt"], ["chk"], tier=4)], {"chk": command("a.txt")}, config=cfg)
        for sha in ("0" * 40, "deadbeef" * 5):
            print(sha[:12], hosted_ci.gate(h, sha, force=True)["verdict"])
        # pure evaluate: GitHub-shaped run missing head_sha
        print("evaluate, head_sha=None:", hosted_ci.evaluate("abc", ["build"],
              {"check_runs": [{"name": "build", "status": "completed", "conclusion": "success", "head_sha": None}],
               "statuses": [], "required_by_rules": None})[0])
        # both a successful check run and a FAILED commit status with the same name
        print("evaluate, run success + status failure:", hosted_ci.evaluate("abc", ["build"],
              {"check_runs": [{"name": "build", "status": "completed", "conclusion": "success", "head_sha": "abc"}],
               "statuses": [{"context": "build", "state": "failure", "sha": "abc"}], "required_by_rules": None})[0])

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
