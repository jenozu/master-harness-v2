"""D10/D11 variants: gate() cache reuse when the requirement or the source changes in ways other than adding a name.
The cache is dropped only if prior.required is a STRICT subset of required, or the source *type* changed."""
from common import *
from harness import hosted_ci

class R(Case):
    def setup_gate(self, required, path_name="ci.json", extra=None):
        sha = "ab" * 20
        snap = self.tmp / path_name
        snap.write_text(json.dumps({sha: {"check_runs": [{"name": "build", "status": "completed", "conclusion": "success", "head_sha": sha}]}}))
        return sha, {"ci": {"required_hosted_checks": required, "hosted_source": {"type": "file", "path": str(snap)}, **(extra or {})}}

    def retrust(self, h, cfg):
        self.write_config([], {}, config=cfg); h.trust(OWNER)

    def test_a_replace_required_name(self):
        sha, cfg = self.setup_gate(["build"])
        h = self.project([], {}, config=cfg)
        print("[a] required=[build]:", hosted_ci.gate(h, sha)["verdict"])
        self.retrust(h, {"ci": {**cfg["ci"], "required_hosted_checks": ["security-scan"]}})
        g = hosted_ci.gate(h, sha)
        print("[a] required=[security-scan] (never ran):", g["verdict"], "cached:", g["cached"],
              "| forced:", hosted_ci.gate(h, sha, force=True)["verdict"])

    def test_b_swap_one_of_two(self):
        sha, cfg = self.setup_gate(["build"])
        snap = self.tmp / "ci.json"
        snap.write_text(json.dumps({sha: {"check_runs": [{"name": n, "status": "completed", "conclusion": "success", "head_sha": sha} for n in ("build", "lint")]}}))
        cfg["ci"]["required_hosted_checks"] = ["build", "lint"]
        h = self.project([], {}, config=cfg)
        print("[b] required=[build, lint]:", hosted_ci.gate(h, sha)["verdict"])
        self.retrust(h, {"ci": {**cfg["ci"], "required_hosted_checks": ["build", "security-scan"]}})
        g = hosted_ci.gate(h, sha)
        print("[b] required=[build, security-scan]:", g["verdict"], "cached:", g["cached"],
              "| forced:", hosted_ci.gate(h, sha, force=True)["verdict"])

    def test_c_other_file_source(self):
        sha, cfg = self.setup_gate(["build"])
        h = self.project([], {}, config=cfg)
        print("[c] source ci.json:", hosted_ci.gate(h, sha)["verdict"])
        empty = self.tmp / "other.json"; empty.write_text(json.dumps({sha: {"check_runs": []}}))
        self.retrust(h, {"ci": {**cfg["ci"], "hosted_source": {"type": "file", "path": str(empty)}}})
        g = hosted_ci.gate(h, sha)
        print("[c] source other.json (no results):", g["verdict"], "cached:", g["cached"],
              "| forced:", hosted_ci.gate(h, sha, force=True)["verdict"])

    def test_d_branch_rules_turned_on(self):
        sha, cfg = self.setup_gate(["build"])
        h = self.project([], {}, config=cfg)
        print("[d] require_branch_rules off:", hosted_ci.gate(h, sha)["verdict"])
        self.retrust(h, {"ci": {**cfg["ci"], "require_branch_rules": True}})
        g = hosted_ci.gate(h, sha)
        print("[d] require_branch_rules on (rules unknown):", g["verdict"], "cached:", g["cached"],
              "| forced:", hosted_ci.gate(h, sha, force=True)["verdict"])

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
