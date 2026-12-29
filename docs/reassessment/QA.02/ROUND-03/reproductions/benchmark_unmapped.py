"""Measured incremental verification on a synthetic project (no network, no models).

Six components, each with its own check (a script that sleeps SECONDS to stand in for real test time).
An agent task changes one component per iteration. We record, for each verification, what the harness
actually selected, executed, reused and invalidated, and compare with re-running every check.
Numbers are measured wall-clock times on this machine; they are not token or cost estimates.
"""
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path.cwd()  # run from the pinned implementation repository root
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from support import init_repo  # noqa: E402

from harness import authz, gitops  # noqa: E402
from harness.core import Harness  # noqa: E402

SECONDS = 0.4
COMPONENTS = ["auth", "billing", "search", "ui", "api", "jobs"]
CHECK = f"import sys, time\ntime.sleep({SECONDS})\nprint('checked', sys.argv[1])\n"


def build(tmp):
    root = tmp / "app"
    init_repo(root, {"check.py": CHECK, ".gitignore": ".harness/\n",
                     **{f"{c}/mod.py": "v0\n" for c in COMPONENTS}})
    commands = {c: {"argv": ["{python}", "check.py", c], "inputs": [f"{c}/**"]} for c in COMPONENTS}
    tasks = [{"id": f"T{i}", "phase": "1", "type": "AGENT", "title": f"change {c}", "files": [f"{c}/**"],
              "verify": COMPONENTS, "depends_on": [f"T{i - 1}"] if i else []} for i, c in enumerate(COMPONENTS)]
    (root / ".harness").mkdir()
    # Without a component map every change counts for every check, so reuse requires declaring one.
    component_map = {c: {"paths": [f"{c}/**"], "checks": [c]} for c in COMPONENTS}
    for name, body in {"project.json": {"schema_version": 1, "project_id": "bench", "components": {}},
                       "commands.json": {"commands": commands},
                       "plan.json": {"phases": [{"id": "1"}], "tasks": tasks}}.items():
        (root / ".harness" / name).write_text(json.dumps(body))
    h = Harness(root)
    h.trust(authz.Signer(authz.generate(1024)))  # throwaway benchmark key
    return h


def iteration(h, tid, component, n):
    claim = h.claim(tid, f"agent-{n}")
    work = Path(claim["worktree"])
    (work / component / "mod.py").write_text(f"v{n}\n")
    gitops.git(work, "add", "-A")
    gitops.git(work, *gitops.IDENTITY, "commit", "-qm", f"change {component}")
    h.renew(tid, f"agent-{n}")
    h.submit(h.template(tid))
    h.verify(tid)
    return dict(h.last_metrics)


def main():
    tmp = Path(tempfile.mkdtemp(prefix="hv2-bench-"))
    try:
        h = build(tmp)
        rows = [iteration(h, f"T{i}", c, i + 1) for i, c in enumerate(COMPONENTS)]
        total_selected = sum(r["checks_selected"] for r in rows)
        total_executed = sum(r["checks_executed"] for r in rows)
        total_reused = sum(r["checks_reused"] for r in rows)
        out = {"components": len(COMPONENTS), "simulated_check_seconds": SECONDS, "iterations": [
            {k: r[k] for k in ("task_id", "checks_available", "checks_selected", "checks_executed",
                               "checks_reused", "seconds")} |
            {"invalidated": [f"{i['command']}: {'; '.join(i['reasons'])}" for i in r["evidence_invalidated"]]}
            for r in rows],
            "totals": {"checks_selected": total_selected, "checks_executed": total_executed,
                       "checks_reused": total_reused,
                       "verification_seconds_measured": round(sum(r["seconds"] for r in rows), 2),
                       "all_checks_every_time_would_execute": total_selected,
                       "executions_avoided": total_selected - total_executed},
            "states": h.states()}
        h.close()
        print(json.dumps(out, indent=1))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(tmp.parent / "app.worktrees", ignore_errors=True)


if __name__ == "__main__":
    main()
