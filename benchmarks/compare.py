"""Spec section 33: the same synthetic workload through master-harness (V1) and this harness.

    python benchmarks/compare.py --reference <clone of jenozu/master-harness> [--checks 10]

Disposable repositories only; no models, no network. The "owner" trust is for those throwaway projects.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from support import CHECK, command, init_repo  # noqa: E402

from harness import authz  # noqa: E402
from harness.core import Harness  # noqa: E402
from harness.scheduler import Scheduler  # noqa: E402

# Demo only: a throwaway owner key held in memory. Real owners use `harness owner init`.
OWNER = authz.Signer(authz.generate(2048))


def timed(fn):
    start = time.perf_counter()
    value = fn()
    return value, round(time.perf_counter() - start, 2)


def v1(reference, base, checks, failing, human):
    """master-harness: tasks.json script tasks run by run_checks.py."""
    init_repo(base, {"check.py": CHECK, "ok.txt": "ok\n"})
    shutil.copytree(reference / "template" / ".taskmaster", base / ".taskmaster")
    tasks = [{"id": i, "title": f"c{i}", "status": "pending", "phase": 0, "dependencies": [], "runner": "script",
              "testStrategy": "x", "check": [["python", "check.py", "missing" if i == failing else "ok.txt"]]}
             for i in range(1, checks + 1)]
    if human:
        tasks[0]["human"] = True
        tasks[0]["runner"] = "agent"
        for t in tasks[1:]:
            t["dependencies"] = [1]
    (base / ".taskmaster" / "tasks" / "tasks.json").write_text(json.dumps(
        {"master": {"tasks": tasks, "metadata": {"phases": [{"id": 0, "name": "p"}]}}}))

    def run():
        return subprocess.run([sys.executable, ".taskmaster/run_checks.py", "run"], cwd=base,
                              capture_output=True, text=True)

    def done():
        data = json.loads((base / ".taskmaster" / "tasks" / "tasks.json").read_text(encoding="utf-8"))
        return sum(t["status"] == "done" for t in data["master"]["tasks"])

    first, seconds = timed(run)
    after = done()
    _, again = timed(run)
    return {"exit_code": first.returncode, "tasks_done": after, "seconds": seconds, "rerun_seconds": again}


def v2(base, checks, failing, human):
    init_repo(base, {"check.py": CHECK, "ok.txt": "ok\n", ".gitignore": ".harness/\n"})
    tasks = [{"id": f"T{i}", "phase": "1", "type": "SCRIPT", "verify": [f"c{i}"]} for i in range(1, checks + 1)]
    if human:
        tasks[0] = {"id": "T1", "phase": "1", "type": "HUMAN"}
        for t in tasks[1:]:
            t["depends_on"] = ["T1"]
    folder = base / ".harness"
    folder.mkdir()
    (folder / "project.json").write_text(json.dumps({"schema_version": 1, "project_id": "bench"}))
    (folder / "commands.json").write_text(json.dumps({"commands": {
        f"c{i}": command("missing" if i == failing else "ok.txt", purpose=str(i)) for i in range(1, checks + 1)}}))
    (folder / "plan.json").write_text(json.dumps({"phases": [{"id": "1"}], "tasks": tasks}))
    h = Harness(base)
    try:
        h.trust(OWNER)

        def run():
            return Scheduler(h, {}, log=lambda *_: None).run()

        first, seconds = timed(run)
        _, again = timed(run)
        return {"exit_code": first["exit_code"], "tasks_done": first["completed"], "seconds": seconds,
                "rerun_seconds": again}
    finally:
        h.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", required=True)
    parser.add_argument("--checks", type=int, default=10)
    a = parser.parse_args()
    reference = Path(a.reference).resolve()
    scenarios = {"all_pass": (0, False), "second_check_fails": (2, False), "blocked_on_human": (0, True)}
    work = Path(tempfile.mkdtemp(prefix="hv2-bench-"))
    try:
        out = {"checks": a.checks, "python": sys.version.split()[0], "platform": sys.platform}
        for name, (failing, human) in scenarios.items():
            out[name] = {"v1": v1(reference, work / f"v1-{name}", a.checks, failing, human),
                         "v2": v2(work / f"v2-{name}", a.checks, failing, human)}
        print(json.dumps(out, indent=2))
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
