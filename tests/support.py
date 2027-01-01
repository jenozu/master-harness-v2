"""Disposable synthetic repositories for tests and demos. No network, no models."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from harness import authz, gitops  # noqa: E402
from harness.adapters import ManualAdapter, MockAdapter  # noqa: E402
from harness.core import Harness  # noqa: E402
from harness.scheduler import Scheduler  # noqa: E402

os.environ.pop("HARNESS_AGENT_ID", None)

# A test owner key (small for speed). Production keys are 3072-bit and passphrase-sealed on disk.
OWNER = authz.Signer(authz.generate(1024))
INTRUDER = authz.Signer(authz.generate(1024))  # a key that is not the project's owner

# check.py FILE...: fails if a file is missing or contains BUG
CHECK = """import pathlib, sys
for name in sys.argv[1:]:
    p = pathlib.Path(name)
    if not p.is_file() or "BUG" in p.read_text():
        print("check failed:", name); sys.exit(1)
print("ok", *sys.argv[1:])
"""


def command(*args, **extra):
    return {"argv": ["{python}", "check.py", *args], **extra}


def agent(tid, files, verify, phase="1", depends_on=(), **extra):
    return {"id": tid, "phase": phase, "title": tid, "type": "AGENT", "files": list(files),
            "verify": list(verify), "depends_on": list(depends_on), **extra}


def init_repo(path, files):
    path.mkdir(parents=True, exist_ok=True)
    gitops.git(path, "init", "-q", "-b", "main")
    gitops.git(path, "config", "core.autocrlf", "false")
    for name, text in files.items():
        target = path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
    gitops.git(path, "add", "-A")
    gitops.git(path, *gitops.IDENTITY, "commit", "-qm", "initial")


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="hv2-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = self.tmp / "app"
        self._open = []

    def tearDown(self):
        for h in self._open:
            h.close()

    def project(self, tasks, commands, phases=({"id": "1"},), config=None, files=None, trust=True):
        init_repo(self.root, {"check.py": CHECK, "README.md": "app\n", ".gitignore": ".harness/\n",
                              **(files or {})})
        self.write_config(tasks, commands, phases, config)
        h = self.open()
        if trust:
            h.trust(OWNER)
        return h

    def write_config(self, tasks, commands, phases=({"id": "1"},), config=None):
        folder = self.root / ".harness"
        folder.mkdir(exist_ok=True)
        data = {"project.json": {"schema_version": 1, "project_id": "synthetic", **(config or {})},
                "commands.json": {"commands": commands},
                "plan.json": {"phases": list(phases), "tasks": tasks}}
        for name, body in data.items():
            (folder / name).write_text(json.dumps(body), encoding="utf-8")

    def open(self):
        h = Harness(self.root)
        self._open.append(h)
        return h

    def schedule(self, h, script=None, manual_only=False):
        mock = MockAdapter("mock", script=script or {})
        adapters = {"manual": ManualAdapter("manual")} if manual_only else {"mock": mock}
        scheduler = Scheduler(h, adapters, log=lambda *_: None)
        return scheduler.run(), mock

    def implement(self, h, tid, agent_id, files, submit=True):
        """Act as a manual agent: claim (if needed), write files, commit, hand off."""
        claim = h.live_claim(tid) or h.claim(tid, agent_id)
        h.renew(tid, agent_id)
        work = Path(claim["worktree"])
        for name, text in files.items():
            (work / name).parent.mkdir(parents=True, exist_ok=True)
            (work / name).write_text(text, encoding="utf-8", newline="\n")
        gitops.git(work, "add", "--", *files)
        gitops.git(work, *gitops.IDENTITY, "commit", "-qm", tid)
        body = h.template(tid)
        if submit:
            h.submit(body)
        return body
