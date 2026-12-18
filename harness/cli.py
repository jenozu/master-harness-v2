"""`python -m harness <command>`. Exit codes: 0 ok, 1 failure, 3 blocked, 4 invalid, 5 interrupted."""
import argparse
import json
import os
import platform
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

from . import __version__, adapters, ci, context, dashboard, discover, gitops, graph, report
from .core import Harness
from .executor import aggregate, resolve
from .scheduler import Scheduler
from .util import (EXIT_BLOCKED, EXIT_CONFIG, EXIT_FAIL, EXIT_INTERRUPTED, EXIT_OK, ConfigError, HarnessError,
                   Refused, read_json, write_json)

RUNTIME_IGNORE = "state.db*\nruns/\npackets/\ninbox/\nhandoffs/\nbackups/\noutbox.json\n*.tmp\n"


def emit(a, data, text=None):
    if a.json or text is None:
        print(json.dumps(data, indent=2, default=str))
    else:
        print(text)


def confirm(word):
    """Owner decisions need a person at a terminal."""
    if not sys.stdin.isatty():
        raise Refused("this is an owner decision: run it yourself in an interactive terminal")
    try:
        answer = input(f"Type '{word}' to confirm: ")
    except EOFError:  # Windows reports the null device as a terminal
        raise Refused("this is an owner decision: run it yourself in an interactive terminal")
    if answer.strip() != word:
        raise Refused("not confirmed")


def cmd_init(a):
    folder = Path(a.project) / ".harness"
    if (folder / "project.json").exists():
        raise Refused(f"{folder} already exists; nothing overwritten")
    name = a.name or "".join(c if c.isalnum() or c in "._-" else "-" for c in Path(a.project).resolve().name)
    write_json(folder / "project.json", {"schema_version": 1, "project_id": name, "objective": "",
                                         "repositories": {"main": {"path": ".", "baseline": "HEAD"}},
                                         "instructions": [], "limits": {}, "components": {}, "ci": {},
                                         "approvals": {"preauthorized": []}, "adapters": {}})
    write_json(folder / "commands.json", {"commands": {}})
    write_json(folder / "plan.json", {"phases": [], "tasks": []})
    (folder / ".gitignore").write_text(RUNTIME_IGNORE, encoding="utf-8", newline="\n")
    print(f"created {folder}\nnext: harness discover --write, edit commands.json and plan.json, "
          "harness validate, harness trust")


def cmd_discover(a):
    inventory = discover.discover(a.project)
    if a.write:
        folder = Path(a.project) / ".harness"
        write_json(folder / "inventory.json", inventory)
        write_json(folder / "commands.proposed.json", {"commands": inventory["proposed_commands"]})
        print(f"wrote {folder / 'inventory.json'} and commands.proposed.json. Nothing was executed; copy the "
              "commands you approve into commands.json.")
    else:
        emit(a, inventory)


def cmd_plan(a, h=None):
    if a.action == "import":
        text = Path(a.source).read_text(encoding="utf-8-sig")
        out = Path(a.project) / ".harness" / "plan.draft.json"
        draft = discover.plan_from_markdown(text, a.source)
        write_json(out, draft)
        print(f"{len(draft['tasks'])} open task(s), {len(draft['imported_as_done_unverified'])} ticked (unverified) "
              f"-> {out}")
    else:
        folder = Path(a.project) / ".harness"
        commands = list(read_json(folder / "commands.json").get("commands", {}))
        print(discover.PLANNING_PACKET.format(sources=a.source or "(name them)", commands=commands))


def cmd_validate(a, h):
    overlaps = graph.unordered_overlaps(h.project)
    emit(a, {"valid": True, "tasks": len(h.project.tasks), "serialised_overlaps": overlaps,
             "trusted": h.trusted()},
         f"valid: {len(h.project.tasks)} task(s), {len(h.project.commands)} command(s); "
         f"{'trusted' if h.trusted() else 'NOT trusted (run `harness trust`)'}"
         + "".join(f"\n  {x} and {y} share files: they will run one after the other" for x, y in overlaps))


def cmd_trust(a, h):
    for cid, c in h.project.commands.items():
        flags = [k for k in ("network", "modifies_files", "requires_credentials") if c[k]]
        print(f"  command {cid}: {c['argv']} {' '.join(flags)}")
    for name, cfg in h.project.adapters.items():
        print(f"  adapter {name}: {cfg.get('type')} {cfg.get('argv', '')}")
    for p in h.project.preauthorized:
        print(f"  preauthorised: {p}")
    print(f"  plan: {len(h.project.tasks)} task(s)")
    confirm("trust")
    h.trust(a.approver)
    print("trusted and loaded")


def cmd_status(a, h):
    s = report.status(h)
    if a.json:
        return emit(a, s)
    v = s["verified_completion"]
    print(f"{s['project']}: {v['completed']}/{v['total']} accepted, {s['implemented_not_accepted']} awaiting "
          f"acceptance{', PAUSED' if s['paused'] else ''}{'' if s['trusted'] else ', CONFIG NOT TRUSTED'}")
    for pid, p in s["phases"].items():
        print(f"  phase {pid} {p['name']}: {p['status']} ({p['completed']}/{p['total']})")
    for t in s["tasks"]:
        if t["state"] not in ("COMPLETED", "PLANNED", "CANCELLED"):
            print(f"  {t['id']} {t['state']}: {t['note'].splitlines()[0][:100] if t['note'] else t['title']}")
    if s["approvals"]:
        print(f"{len(s['approvals'])} decision(s) waiting: harness approvals list")


def cmd_next(a, h):
    h.require_trust()
    h.promote()
    ready = [{"task": t, "type": h.project.tasks[t]["type"], "title": h.project.tasks[t]["title"]}
             for t, s in h.states().items() if s == "READY" and t in h.project.tasks]
    review = [t for t, s in h.states().items() if s == "AWAITING_VERIFICATION" and h.project.tasks[t]["review"]
              and not h.live_claim(t)]
    open_claims = h.store.all("SELECT task_id,agent_id,generation FROM claims WHERE status='active'")
    for c in open_claims:
        c["packet"] = str(h.project.dir / "packets" / f"{c['task_id']}-g{c['generation']}.md")
    emit(a, {"ready": ready, "awaiting_review": review, "assigned": open_claims})


def cmd_start(a, h):
    result = Scheduler(h, log=(lambda *x: None) if a.json else print).run(dry_run=a.dry_run)
    if a.json or a.dry_run:
        emit(a, result)
    else:
        print(f"{result['outcome']}: {result['completed']}/{result['total']} accepted")
        for w in result["waiting"]:
            print(f"  {w['task']} {w['state']}: {w['why']}")
    return result["exit_code"]


def cmd_pause(a, h):
    h.store.set_meta("paused", True)
    if a.cancel_running:
        h.store.set_meta("cancel_requested", True)
    h.store.event("paused", "owner")
    print("paused; `harness resume` continues")


def cmd_resume(a, h):
    h.store.set_meta("paused", False)
    h.store.set_meta("cancel_requested", False)
    h.store.event("resumed", "owner")
    return cmd_start(a, h)


def cmd_reconcile(a, h):
    h.require_trust()
    Scheduler(h, log=print).collect()
    emit(a, h.reconcile())


def cmd_recover(a, h):
    kept = h.recover(a.task, a.confirm_stopped)
    print(f"{a.task} is {h.task(a.task)['state']}; uncommitted files preserved: {kept or 'none'}")


def cmd_task(a, h):
    if a.action == "show":
        row = h.task(a.task)
        row["claim"] = h.live_claim(a.task)
        row["events"] = h.store.events(a.task, 20)
        return emit(a, row)
    if a.action == "retry":
        h._refuse_agent("reset a task's retry limit")
        from .state import move
        move(h.store, a.task, "READY", "owner", "owner", note=h.task(a.task)["note"], attempts=0)
        return print(f"{a.task} is READY again")
    if not a.agent:
        raise ConfigError("--agent is required")
    if a.action == "claim":
        claim = h.claim(a.task, a.agent)
        h.renew(a.task, a.agent)
        packet = context.build(h, a.task)
        emit(a, {**claim, "packet": str(packet)},
             f"claimed {a.task} (generation {claim['generation']})\nworktree: {claim['worktree']}\npacket: {packet}")
    elif a.action == "renew":
        h.renew(a.task, a.agent)
        print("renewed")
    elif a.action == "release":
        h.release(a.task, a.agent)
        print("released; worktree kept")
    elif a.action == "fail":
        h.fail(a.task, a.agent, a.reason or "reported failed by agent")
        print(f"{a.task} is {h.task(a.task)['state']}")
    elif a.action == "complete":
        h._claim_for(a.task, a.agent)
        body = h.template(a.task)
        if "verdict" in body:
            if not a.verdict:
                raise ConfigError("a review needs --verdict approve|reject")
            body.update(verdict=a.verdict, findings=[a.reason] if a.reason else [])
        h.submit(body)
        print(f"handoff accepted; {a.task} is {h.task(a.task)['state']}")


def cmd_checks(a, h):
    h.require_trust()
    if a.action == "verify":
        verdict = h.verify(a.names[0]) if a.names else None
        if verdict is None:
            raise ConfigError("give a task id")
        print(f"{verdict}: {a.names[0]} is {h.task(a.names[0])['state']}")
        return EXIT_OK if verdict == "PASSED" else EXIT_FAIL
    if a.action == "plan":
        if not a.names:
            return emit(a, {c: d["argv"] for c, d in h.project.commands.items()})
        task = h.task(a.names[0])
        out = {"task": task["id"], "declared": task["spec"]["verify"]}
        if task["head_sha"] and h.project.components:
            out["impact"] = ci.plan(h.project, h.store, task["base_sha"], task["head_sha"],
                                    task["spec"]["repository"], cwd=task["worktree"])
        return emit(a, out)
    names = a.names or [c for c, d in h.project.commands.items() if d["mandatory"]]
    unknown = [n for n in names if n not in h.project.commands]
    if unknown:
        raise Refused(f"not in the approved manifest: {unknown}")
    trees = {r: h.project.repo_path(r) for r in h.project.repos}
    results = h.run_checks(names, trees, exact=a.exact, reuse=not a.no_reuse)
    verdict = aggregate(results)
    lines = [f"{r['command_id']}: {r['status']}{' (reused)' if r['reused'] else ''}" for r in results]
    lines += [h.executor.excerpt(r) for r in results if r["status"] not in ("PASSED", "SKIPPED")]
    emit(a, {"aggregate": verdict, "results": [{k: r.get(k) for k in ("command_id", "status", "id", "reused")}
                                               for r in results]}, "\n".join(lines + [f"aggregate: {verdict}"]))
    return EXIT_OK if verdict == "PASSED" else EXIT_INTERRUPTED if verdict == "INCOMPLETE" else EXIT_FAIL


def cmd_evidence(a, h):
    row = h.store.one("SELECT * FROM runs WHERE id=?", int(str(a.run).replace("run-", "")))
    if not row:
        raise Refused("no such run")
    row["record"] = json.loads(row["record"])
    emit(a, {**row, "logs_intact": h.executor.logs_intact(row)},
         h.executor.excerpt(row, 40) + f"\ncheckpoints: {row['checkpoints']}  logs intact: {h.executor.logs_intact(row)}")


def cmd_handoff(a, h):
    if a.action == "create":
        if a.output:
            h.write_template(a.target, a.output)
            return print(f"wrote {a.output}")
        return emit(a, h.template(a.target))
    body = read_json(a.target)
    if a.action == "validate":
        h._validate(body)
        return print("valid")
    h.submit(body)
    print(f"accepted; {body['task_id']} is {h.task(body['task_id'])['state']}")


def cmd_approvals(a, h):
    if a.action == "list":
        rows = h.store.all("SELECT * FROM approvals WHERE status='pending'")
        return emit(a, rows, "\n".join(f"{r['id']}: {r['operation']} on {r['target']} @ {r['checkpoint'][:12] or '-'}"
                                       f"\n    {r['reason']}" for r in rows) or "nothing pending")
    if a.id is None:
        raise ConfigError("give an approval id")
    row = h.store.one("SELECT * FROM approvals WHERE id=?", a.id)
    if not row:
        raise Refused("no such approval")
    if a.action == "show":
        return emit(a, row)
    emit(a, row)
    confirm(str(a.id))
    h.decide(a.id, a.action == "approve", a.approver, a.expires_in)
    print(f"{a.action}d")


def cmd_agents(a, h):
    if a.action == "reset":
        h.store.set_meta(f"adapter_down:{a.name}", None)
        return print(f"{a.name} marked available")
    rows = adapters.describe(adapters.load(h.project))
    for r in rows:
        r["cooling_down"] = h.store.get_meta(f"adapter_down:{r['name']}")
    emit(a, {"adapters": rows, "assignments": report.status(h)["agents"]})


def cmd_ci(a, h):
    emit(a, ci.plan(h.project, h.store, a.base, a.head, a.repo, a.tier))


def cmd_dashboard(a, h):
    if a.html:
        Path(a.html).write_text(dashboard.render(h), encoding="utf-8")
        return print(f"wrote {a.html}")
    srv = dashboard.server(h, a.port)
    print(f"http://127.0.0.1:{srv.server_address[1]}/  (Ctrl+C to stop)")
    srv.serve_forever()


def cmd_export(a, h):
    data = report.export(h)
    if a.output:
        write_json(a.output, data)
        print(f"wrote {a.output} (a summary, not authoritative state)")
    else:
        emit(a, data)


def cmd_import(a, h):
    data = read_json(a.file)
    confirm("import")
    print(f"restored branch references for: {report.restore(h, data)}; all work will be re-verified")


def cmd_backup(a, h):
    from .util import now
    print(h.store.backup(a.output or h.project.dir / "backups" / f"state-{now():%Y%m%dT%H%M%S}.db"))


def cmd_metrics(a, h):
    emit(a, report.metrics(h))


def cmd_doctor(a):
    checks = [("python >= 3.10", sys.version_info >= (3, 10), platform.python_version()),
              ("sqlite", True, sqlite3.sqlite_version),
              ("git", bool(shutil.which("git")), shutil.which("git") or "not found")]
    try:
        h = Harness(a.project)
        problems = h.store.integrity()
        checks.append(("project configuration", True, h.project.id))
        checks.append(("state database", not problems, "; ".join(problems) or "sound"))
        checks.append(("configuration trusted", h.trusted(), "" if h.trusted() else "run `harness trust`"))
        for cid, c in h.project.commands.items():
            exe = resolve(c, h.project.repo_path(next(iter(h.project.repos))))
            checks.append((f"command {cid}", bool(exe), exe or f"{c['argv'][0]} not installed"))
        for name, repo in h.project.repos.items():
            ok = gitops.git(repo["path"], "rev-parse", "--verify", "-q", repo["baseline"], check=False).returncode == 0
            checks.append((f"repository {name}", ok, str(repo["path"])))
    except HarnessError as e:
        checks.append(("project configuration", False, str(e)))
    emit(a, [{"check": c, "ok": ok, "detail": d} for c, ok, d in checks],
         "\n".join(f"[{'ok' if ok else 'PROBLEM'}] {c}: {d}" for c, ok, d in checks))
    return EXIT_OK if all(ok for _, ok, _ in checks) else EXIT_FAIL


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(EXIT_CONFIG, f"error: {message}\n")


def parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--project", "-C", default=argparse.SUPPRESS, help="project root (default: .)")
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="machine-readable output")
    p = Parser(prog="harness", parents=[common], description=__doc__)
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True, parser_class=Parser)

    def add(name, fn, help, needs_project=True):
        s = sub.add_parser(name, parents=[common], help=help)
        s.set_defaults(fn=fn, needs=needs_project)
        return s

    add("init", cmd_init, "create .harness/ in a repository", False).add_argument("--name")
    add("discover", cmd_discover, "inventory a repository and propose commands", False) \
        .add_argument("--write", action="store_true")
    s = add("plan", cmd_plan, "import a checklist or print a planning assignment", False)
    s.add_argument("action", choices=["import", "packet"])
    s.add_argument("source", nargs="?")
    add("validate", cmd_validate, "validate configuration and dependency graph")
    add("trust", cmd_trust, "owner: authorise commands, policy and plan").add_argument("--approver", default="owner")
    add("status", cmd_status, "project status")
    add("next", cmd_next, "what is eligible and assigned")
    for name, fn, text in (("start", cmd_start, "run the orchestrator"), ("resume", cmd_resume, "unpause and run")):
        add(name, fn, text).add_argument("--dry-run", action="store_true")
    add("pause", cmd_pause, "stop scheduling").add_argument("--cancel-running", action="store_true")
    add("reconcile", cmd_reconcile, "recover state after an interruption")
    s = add("recover", cmd_recover, "release an interrupted or stale assignment")
    s.add_argument("task")
    s.add_argument("--confirm-stopped", action="store_true")
    s = add("task", cmd_task, "claim and manage one task")
    s.add_argument("action", choices=["claim", "show", "renew", "release", "complete", "fail", "retry"])
    s.add_argument("task")
    s.add_argument("--agent")
    s.add_argument("--reason")
    s.add_argument("--verdict", choices=["approve", "reject"])
    s = add("checks", cmd_checks, "plan, run or verify checks")
    s.add_argument("action", choices=["plan", "run", "verify"])
    s.add_argument("names", nargs="*", help="command ids (run) or a task id (plan, verify)")
    s.add_argument("--exact", action="store_true")
    s.add_argument("--no-reuse", action="store_true")
    s = add("evidence", cmd_evidence, "show one execution record")
    s.add_argument("action", choices=["show"])
    s.add_argument("run")
    s = add("handoff", cmd_handoff, "create, validate or submit handoffs")
    s.add_argument("action", choices=["create", "validate", "submit"])
    s.add_argument("target", help="task id (create) or JSON file")
    s.add_argument("--output", "-o")
    s = add("approvals", cmd_approvals, "owner decisions")
    s.add_argument("action", choices=["list", "show", "approve", "deny"])
    s.add_argument("id", nargs="?", type=int)
    s.add_argument("--approver", default="owner")
    s.add_argument("--expires-in", type=float, help="seconds")
    s = add("agents", cmd_agents, "adapters and assignments")
    s.add_argument("action", choices=["list", "reset"])
    s.add_argument("name", nargs="?")
    s = add("ci", cmd_ci, "dry-run CI impact plan")
    s.add_argument("action", choices=["plan"])
    s.add_argument("--base", required=True)
    s.add_argument("--head", default="HEAD")
    s.add_argument("--repo")
    s.add_argument("--tier", type=int, default=2, choices=[1, 2, 3, 4])
    s = add("dashboard", cmd_dashboard, "local status page")
    s.add_argument("--port", type=int, default=8765)
    s.add_argument("--html")
    add("export", cmd_export, "portable summary").add_argument("--output", "-o")
    add("import", cmd_import, "owner: recovery from an export").add_argument("file")
    add("backup", cmd_backup, "copy the state database").add_argument("--output", "-o")
    add("metrics", cmd_metrics, "locally measured counts")
    add("doctor", cmd_doctor, "check the setup", False)
    return p


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    a = parser().parse_args(argv)
    a.project = getattr(a, "project", os.environ.get("HARNESS_PROJECT", "."))
    a.json = getattr(a, "json", False)
    h = None
    try:
        if a.needs:
            h = Harness(a.project)
            code = a.fn(a, h)
        else:
            code = a.fn(a)
        return code or EXIT_OK
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return EXIT_INTERRUPTED
    except HarnessError as e:
        print(f"error: {e}", file=sys.stderr)
        return e.exit_code
    except (OSError, sqlite3.Error, subprocess.SubprocessError, ValueError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return EXIT_BLOCKED if isinstance(e, sqlite3.OperationalError) else EXIT_FAIL
    finally:
        if h:
            h.close()
