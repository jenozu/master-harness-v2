"""Owner decision D.03: the repository's own `required` gate covers Windows and Linux and fails closed."""
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from harness import hosted_ci

WORKFLOW = (Path(__file__).resolve().parent.parent / ".github" / "workflows" / "test.yml").read_text(encoding="utf-8")


def job(name):
    found = re.search(rf"^  {name}:\n((?:    .*\n|\s*\n)+)", WORKFLOW, re.M)
    assert found, f"job {name} is missing"
    return found.group(1)


class WorkflowShape(unittest.TestCase):
    def test_mandatory_platforms_are_in_the_matrix_and_macos_is_not(self):
        test = job("test")
        self.assertIn("os: [ubuntu-latest, windows-latest]\n", test)
        self.assertIn('python: ["3.12"]\n', test)
        self.assertRegex(test, r'- os: ubuntu-latest\n\s+python: "3\.10"')
        self.assertNotRegex(test, r"exclude:|continue-on-error|macos")

    def test_required_always_reports_and_depends_on_every_job(self):
        required = job("required")
        self.assertIn("needs: [changes, test]\n", required)
        self.assertIn("if: always()\n", required)
        self.assertNotIn("continue-on-error", WORKFLOW)


@unittest.skipIf(os.name == "nt" or not shutil.which("bash"), "the gate script runs on an ubuntu runner")
class GateScript(unittest.TestCase):
    def gate(self, changes, code, test):
        script = job("required").split("run: |\n", 1)[1]
        for expression, value in (("needs.changes.result", changes), ("needs.changes.outputs.code", code),
                                  ("needs.test.result", test)):
            script = script.replace("${{ %s }}" % expression, value)
        self.assertNotIn("${{", script, "an input of the gate is not exercised by this test")
        # GitHub runs `shell: bash` steps with these options.
        return subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", script],
                              capture_output=True).returncode

    def test_passes_only_on_success_or_a_documentation_only_skip(self):
        results = ("success", "failure", "cancelled", "skipped", "")
        passing = {(c, code, t) for c in results for code in ("true", "false", "") for t in results
                   if self.gate(c, code, t) == 0}
        self.assertEqual(passing, {("success", "true", "success"), ("success", "false", "skipped")})


class ExactCommit(unittest.TestCase):
    SHA = "a" * 40

    def verdict(self, *runs):
        return hosted_ci.evaluate(self.SHA, ["required"], {"check_runs": list(runs)})[0]

    def run_(self, name, conclusion, sha=None, rid=1):
        return {"name": name, "status": "completed", "conclusion": conclusion, "head_sha": sha or self.SHA, "id": rid}

    def test_a_cancelled_optional_macos_run_does_not_block_a_green_gate(self):
        macos = self.run_("test (macos-latest, 3.12)", "cancelled", rid=2)
        self.assertEqual(self.verdict(self.run_("required", "success"), macos), hosted_ci.ELIGIBLE)

    def test_the_gate_is_needed_on_the_exact_commit(self):
        for label, runs in {"missing": [], "other sha": [self.run_("required", "success", "b" * 40)],
                            "cancelled": [self.run_("required", "cancelled")],
                            "failed": [self.run_("required", "failure")]}.items():
            with self.subTest(label):
                self.assertEqual(self.verdict(*runs), hosted_ci.BLOCKED)


if __name__ == "__main__":
    unittest.main()
