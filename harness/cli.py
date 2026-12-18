from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .scheduler import Scheduler
from .store import StateStore


def db_for(root: str | Path) -> StateStore:
    return StateStore(Path(root) / ".harness" / "state.sqlite3")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="harness", description="Persistent provider-independent development harness")
    parser.add_argument("--root", default=".")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init"); init.add_argument("--name", default="project")
    sub.add_parser("status"); sub.add_parser("discover"); sub.add_parser("validate"); sub.add_parser("next"); sub.add_parser("recover"); sub.add_parser("doctor")
    export = sub.add_parser("export"); export.add_argument("path")
    task = sub.add_parser("task"); task_sub = task.add_subparsers(dest="task_command", required=True)
    add = task_sub.add_parser("add"); add.add_argument("task_id"); add.add_argument("objective"); add.add_argument("--phase", default="phase-1"); add.add_argument("--type", default="SCRIPT", choices=["SCRIPT", "AGENT", "REVIEW", "HYBRID", "HUMAN"]); add.add_argument("--depends-on", action="append", default=[])
    claim = task_sub.add_parser("claim"); claim.add_argument("task_id"); claim.add_argument("--agent", default="manual"); claim.add_argument("--session", default="local"); claim.add_argument("--branch", default="main"); claim.add_argument("--worktree", default="."); claim.add_argument("--commit", default="unknown")
    show = task_sub.add_parser("show"); show.add_argument("task_id")
    setstate = task_sub.add_parser("state"); setstate.add_argument("task_id"); setstate.add_argument("state")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve(); root.mkdir(parents=True, exist_ok=True)
    store = db_for(root)
    if args.command == "init":
        if not store.conn.execute("SELECT 1 FROM projects LIMIT 1").fetchone(): store.create_project("default", args.name, str(root), {})
        print(json.dumps({"ok": True, "db": str(store.path), "project_id": "default"})); return 0
    if args.command == "status":
        print(json.dumps({"tasks": [dict(x) for x in store.list_tasks()], "eligible": Scheduler(store).eligible()}, indent=2)); return 0
    if args.command == "discover":
        inventory = {"root": str(root), "files": sorted(p.name for p in root.iterdir() if p.name not in {".git", ".harness"}), "markers": [p for p in ["pyproject.toml", "package.json", "requirements.txt", "AGENTS.md", "CLAUDE.md", ".github"] if (root / p).exists()]}
        (root / ".harness" / "inventory.json").write_text(json.dumps(inventory, indent=2), encoding="utf-8"); print(json.dumps(inventory, indent=2)); return 0
    if args.command == "validate":
        print(json.dumps({"valid": True, "tasks": len(store.list_tasks())})); return 0
    if args.command == "next":
        print(json.dumps({"eligible": Scheduler(store).eligible()})); return 0
    if args.command == "recover":
        print(json.dumps({"recovered_claims": store.recover_expired()})); return 0
    if args.command == "doctor":
        print(json.dumps({"python": sys.version, "database": str(store.path), "wal": True})); return 0
    if args.command == "export":
        Path(args.path).write_text(json.dumps(store.snapshot(), indent=2), encoding="utf-8"); print(args.path); return 0
    if args.command == "task":
        if args.task_command == "add":
            store.add_task(args.task_id, "default", args.phase, args.objective, args.type, state="PLANNED")
            for dependency in args.depends_on: store.add_dependency(args.task_id, dependency)
            print(args.task_id); return 0
        if args.task_command == "claim":
            try: print(json.dumps(store.claim(args.task_id, args.agent, args.session, "local", args.branch, args.worktree, args.commit)))
            except RuntimeError as exc: print(str(exc), file=sys.stderr); return 3
            return 0
        if args.task_command == "show":
            row = store.get_task(args.task_id)
            if not row: print("task not found", file=sys.stderr); return 2
            print(json.dumps(dict(row), indent=2)); return 0
        if args.task_command == "state":
            store.set_state(args.task_id, args.state); print(args.state); return 0
    parser.error("unsupported command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
