"""Migration from the original master-harness tasks.json (spec section 3/30; previously not built)."""
import json
import shutil

from support import Case, init_repo, CHECK

from harness import discover
from harness.config import Project

V1 = {"master": {"tasks": [
    {"id": 1, "title": "Lint", "status": "pending", "phase": 0, "runner": "script",
     "check": [["python", "check.py", "README.md"], {"cmd": ["python", "check.py", "a.txt"], "timeout": 60}]},
    {"id": 2, "title": "Old work", "status": "done", "phase": 0},
    {"id": 3, "title": "Feature", "status": "pending", "phase": 1, "dependencies": [1, 2], "review": True,
     "testStrategy": "pytest -q", "subtasks": [{"id": 1, "title": "Part", "status": "pending", "dependencies": []}]},
    {"id": 4, "title": "Point DNS", "status": "pending", "phase": 1, "human": True},
    {"id": 5, "title": "Bad", "status": "pending", "phase": 1, "runner": "script", "check": ["rm -rf /"]}],
    "metadata": {"project": "Sample", "phases": [{"id": 0, "name": "A"}, {"id": 1, "name": "B"}]}}}


class MigrationFromV1(Case):
    def test_conversion_is_a_valid_untrusted_draft(self):
        draft = discover.plan_from_v1(V1, "tasks.json")
        tasks = {t["id"]: t for t in draft["plan"]["tasks"]}
        self.assertEqual(tasks["T1"]["type"], "SCRIPT")
        self.assertEqual(tasks["T4"]["type"], "HUMAN")
        self.assertEqual(tasks["T5"]["type"], "HUMAN", "unimportable check becomes a human task")
        self.assertIn("T3.1", tasks)
        self.assertEqual(tasks["T3"]["depends_on"], ["T1", "T2"], "a finished V1 task stays a prerequisite")
        self.assertEqual(tasks["T2"]["type"], "HUMAN", "kept as a blocking re-verification placeholder")
        self.assertEqual([d["id"] for d in draft["imported_as_done_unverified"]], ["T2"])
        self.assertEqual(draft["commands"]["commands"]["t1-1"]["argv"][0], "{python}")
        self.assertTrue(any("T5" in r for r in draft["review_needed"]))
        init_repo(self.root, {"check.py": CHECK, "README.md": "x\n"})
        folder = self.root / ".harness"
        folder.mkdir()
        (folder / "project.json").write_text(json.dumps({"schema_version": 1, "project_id": "sample"}))
        (folder / "commands.json").write_text(json.dumps(draft["commands"]))
        (folder / "plan.json").write_text(json.dumps(draft["plan"]))
        project = Project(self.root)  # passes V2 validation as converted
        self.assertEqual(len(project.tasks), 6)
