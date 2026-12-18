import shutil
from pathlib import Path

from support import Case

from harness.config import Project

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


class Examples(Case):
    def test_every_example_configuration_is_valid(self):
        found = sorted(p.parent for p in EXAMPLES.glob("*/.harness"))
        self.assertEqual(len(found), 6)
        for folder in found:
            with self.subTest(folder.name):
                target = self.tmp / folder.name
                shutil.copytree(folder, target)
                self.assertTrue(Project(target).tasks)
