"""Reproducible end-to-end demonstration on a disposable synthetic project. No models, no network.

    python examples/demo/run_demo.py [--keep DIR]

Two mock agent adapters stand in for two providers. The "owner" actions below are simulated
through the Python API; in real use they are `harness recover` and `harness approvals approve`.
"""
import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from harness import authz, gitops, report  # noqa: E402
from harness.adapters import MockAdapter  # noqa: E402
from harness.core import Harness  # noqa: E402
from harness.scheduler import Scheduler  # noqa: E402

# Demo only: a throwaway owner key held in memory. Real owners use `harness owner init`.
OWNER = authz.Signer(authz.generate(2048))

CHECK = """import pathlib, sys
for name in sys.argv[1:]:
    p = pathlib.Path(name)
    if not p.is_file() or "BUG" in p.read_text():
        sys.exit(f"check failed: {name}")
"""
FILES = ["parser.txt", "format.txt", "config.txt", "report.txt", "license.txt", "cli.txt"]


def build(root):
    root.mkdir(parents=True)
    gitops.git(root, "init", "-q", "-b", "main")
    gitops.git(root, "config", "core.autocrlf", "false")
    (root / "check.py").write_text(CHECK, newline="\n")
    (root / ".gitignore").write_text(".harness/\n", newline="\n")
    gitops.git(root, "add", "-A")
    gitops.git(root, *gitops.IDENTITY, "commit", "-qm", "initial")

    def cmd(*names):
        return {"argv": ["{python}", "check.py", *names]}

    def task(tid, phase, files, check, deps=(), **extra):
        return {"id": tid, "phase": phase, "title": tid, "type": "AGENT", "files": files, "verify": [check],
                "depends_on": list(deps), **extra}

    plan = {"phases": [{"id": "build"}, {"id": "extend"}, {"id": "release"}], "tasks": [
        task("PARSER", "build", ["parser.txt"], "parser"),
        task("FORMAT", "build", ["format.txt"], "format"),
        task("CONFIG", "build", ["config.txt"], "config"),
        task("CONFIG2", "build", ["config.txt"], "config"),  # shares a file: must be serialised
        {"id": "LICENSE", "phase": "build", "type": "HUMAN", "title": "Choose the licence"},
        task("REPORT", "extend", ["report.txt"], "report", ["PARSER"]),
        task("LICFILE", "extend", ["license.txt"], "license", ["LICENSE"]),
        task("CLI", "extend", ["cli.txt"], "cli", ["PARSER", "FORMAT"]),
        {"id": "FINAL", "phase": "release", "type": "SCRIPT", "title": "Integrated acceptance", "tier": 4,
         "verify": ["all"], "depends_on": [{"task": t, "kind": "accepted"}
                                           for t in ("CONFIG2", "REPORT", "LICFILE", "CLI")]},
    ]}
    commands = {n.split(".")[0]: cmd(n) for n in FILES}
    commands["all"] = cmd(*FILES)
    folder = root / ".harness"
    folder.mkdir()
    (folder / "project.json").write_text(json.dumps(
        {"schema_version": 1, "project_id": "demo", "limits": {"max_agents": 3}}))
    (folder / "commands.json").write_text(json.dumps({"commands": commands}))
    (folder / "plan.json").write_text(json.dumps(plan))


def adapters():
    first = MockAdapter("provider-a", script={
        "PARSER": [{"writes": {"parser.txt": "BUG\n"}}],                      # a failing test
        "CONFIG": [{"outcome": "usage_limit", "writes": {"config.txt": "half\n"}}],
    })
    second = MockAdapter("provider-b", script={"CONFIG2": [{"writes": {"config.txt": "base\nextended\n"}}]})
    return {a.name: a for a in (first, second)}


def run(root, log=print):
    build(root)
    h = Harness(root)
    try:
        h.trust(OWNER)
        lost = h.claim("FORMAT", "vanished-worker", lease=-1)  # a worker that disappears mid-task
        (Path(lost["worktree"]) / "format.txt").write_text("unfinished\n")
        providers = adapters()

        log("--- run 1")
        first = Scheduler(h, providers, log).run()
        states_after_first = h.states()
        log(json.dumps(first, indent=1))

        log("--- owner: confirms the lost worker is stopped, and makes the one decision")
        preserved = h.recover("FORMAT", confirm_stopped=True)
        pending = h.store.one("SELECT id FROM approvals WHERE status='pending'")
        h.decide(pending["id"], True, OWNER)

        log("--- run 2")
        second = Scheduler(h, providers, log).run()
        final = h.task("FINAL")
        result = {
            "first_run": first, "states_after_first_run": states_after_first, "second_run": second,
            "preserved_uncommitted": preserved, "metrics": report.metrics(h),
            "integrated_sha": final["head_sha"],
            "integrated_files": sorted(f for f in gitops.tracked(root, final["head_sha"]) if f in FILES),
            "main_untouched": gitops.tracked(root, "main").keys() == {"check.py", ".gitignore"},
            "history_problems": h.store.integrity(),
        }
        log(json.dumps({k: v for k, v in result.items() if k not in ("first_run", "second_run",
                                                                   "states_after_first_run")}, indent=1))
        log(f"RESULT: {second['outcome']} {second['completed']}/{second['total']}")
        return result
    finally:
        h.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--keep", help="build the project here and keep it")
    args = parser.parse_args()
    base = Path(args.keep).resolve() if args.keep else Path(tempfile.mkdtemp(prefix="hv2-demo-"))
    try:
        outcome = run(base / "project")
    finally:
        if not args.keep:
            shutil.rmtree(base, ignore_errors=True)
    sys.exit(0 if outcome["second_run"]["outcome"] == "complete" else 1)
