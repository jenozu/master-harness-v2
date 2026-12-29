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

from . import __version__, adapters, authz, ci, context, dashboard, discover, gitops, graph, hosted_ci, report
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
    from .util import interactive_terminal
    if not interactive_terminal():
        raise Refused("this is an owner decision: run it yourself in an interactive terminal")
    try:
        answer = input(f"Type '{word}' to confirm: ")
    except EOFError:  # Windows reports the null device as a terminal
        raise Refused("this is an owner decision: run it yourself in an interactive terminal")
    if answer.strip() != word:
        raise Refused("not confirmed")


def owner_key():
    """Unlock the owner key at the terminal (the passphrase is never read from arguments, env or a pipe)."""
    from .util import interactive_terminal
    if not interactive_terminal():
        raise Refused("this is an owner decision: run it yourself in an interactive terminal")
    return authz.unlock_interactive()


def cmd_owner(a):
    if a.action == "init":
        from .util import interactive_terminal
        if not interactive_terminal():
            raise Refused("run `harness owner init` yourself in an interactive terminal")
        import getpass
        first = getpass.getpass("New owner passphrase (8+ characters; it is never stored): ")
        if getpass.getpass("Repeat: ") != first:
            raise Refused("the passphrases differ")
        target = getattr(a, "key_file", None) or authz.key_path()
        sealed = authz.create_key_file(first, path=target)
        print(f"owner key {sealed['fingerprint']} written to {target} (Ed25519, format 2, encrypted). Keep a backup of "
              "this file; without it and the passphrase nobody can approve for your projects.")
        return
    if a.action == "show":
        sealed = authz.load_sealed()
        out = {"key_file": str(authz.key_path()), "fingerprint": sealed["fingerprint"], "created": sealed["created"]}
        try:
            h = Harness(a.project)
            out["project_bound_fingerprint"] = h.owner.fingerprint() or "(not bound yet; `harness trust` binds it)"
            h.close()
        except HarnessError:
            pass
        return emit(a, out, "\n".join(f"{k}: {v}" for k, v in out.items()))
    if a.action == "rebind":
        h = Harness(a.project)
        try:
            print("Unlock the CURRENT (outgoing) owner key.")
            old = authz.unlock_interactive("Outgoing passphrase: ", a.old_key, allow_legacy=True)
            print("Unlock the NEW owner key.")
            new = owner_key()
            h.owner.rebind(old, new, h.project.id)
            h.trust(new)
            print(f"project now bound to {new.fingerprint}")
        finally:
            h.close()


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


def cmd_migrate(a):
    """Convert a master-harness tasks.json into V2 drafts. Executes and trusts nothing."""
    source = Path(a.source)
    draft = discover.plan_from_v1(read_json(source), source.name)
    folder = Path(a.project) / ".harness"
    folder.mkdir(parents=True, exist_ok=True)
    write_json(folder / "plan.draft.json", draft["plan"])
    write_json(folder / "commands.proposed.json", draft["commands"])
    write_json(folder / "migration-report.json", {k: v for k, v in draft.items() if k not in ("plan", "commands")})
    print(f"{len(draft['plan']['tasks'])} open task(s), {len(draft['imported_as_done_unverified'])} finished in V1 "
          f"(will be re-verified, not trusted), {len(draft['commands']['commands'])} proposed command(s).")
    for line in draft["review_needed"][:30]:
        print(f"  review: {line}")
    print(f"wrote {folder / 'plan.draft.json'}, commands.proposed.json and migration-report.json")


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
    statement = h.trust_statement()
    for cid in statement["high_risk_commands"]:
        print(f"  HIGH RISK (network/credentials) command {cid}: runs only with a run-command authorization")
    for cid, pins in statement["pins"].items():
        for rel, digest in pins.items():
            print(f"  pinned script for {cid}: {rel} sha256 {digest[:16]}")
    for cid, exe in statement["executables"].items():
        print(f"  {cid} resolves to {exe}")
    print(f"  plan: {len(h.project.tasks)} task(s)")
    print(f"  bound owner key: {h.owner.fingerprint() or '(none yet; this trust binds your key)'}")
    signer = owner_key()
    h.trust(signer)
    print(f"trusted and loaded (signed by {signer.fingerprint})")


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
              and h.task(t)["checks_passed"] and not h.live_claim(t)]
    open_claims = h.store.all("SELECT task_id,agent_id,generation FROM claims WHERE status='active'")
    for c in open_claims:
        c["packet"] = str(h.project.dir / "packets" / f"{c['task_id']}-g{c['generation']}.md")
    emit(a, {"ready": ready, "awaiting_review": review, "assigned": open_claims})


def cmd_start(a, h):
    result = Scheduler(h, log=(lambda *x: None) if a.json else print).run(
        dry_run=a.dry_run, max_seconds=getattr(a, "max_seconds", None))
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
        h.retry(a.task, owner_key())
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
        if task["head_sha"] and task["worktree"]:
            from . import incremental
            trees = h.checkpoints_for(task["id"], create=False)
            commands = h.required_checks(task["id"], task["spec"], trees)
            out["incremental"] = incremental.plan(h, commands, trees, exact=task["spec"]["tier"] >= 4)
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
    return EXIT_OK if verdict == "PASSED" else EXIT_BLOCKED if verdict == "INCOMPLETE" else EXIT_FAIL


def cmd_reassess(a, h):
    """Targeted reassessment packet since a commit (for an independent reviewer or a fresh agent)."""
    from . import incremental
    data = incremental.reassessment(h, a.since, a.repo)
    if a.output:
        write_json(a.output, data)
        return print(f"wrote {a.output}: {len(data['changed_files'])} changed file(s), "
                     f"{len(data['affected_tasks'])} affected task(s), {len(data['unaffected_tasks'])} unaffected")
    emit(a, data)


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
    if a.task and a.action in ("approve", "deny"):  # batch: one unlock, one signed decision per approval
        rows = h.store.all("SELECT * FROM approvals WHERE status='pending' AND task_id=?", a.task)
        if not rows:
            raise Refused(f"nothing pending for {a.task}")
        emit(a, rows)
        signer = owner_key()
        for r in rows:
            h.decide(r["id"], a.action == "approve", signer, a.expires_in)
        return print(f"{a.action}d {len(rows)} decision(s) for {a.task} (each signed)")
    if a.id is None:
        raise ConfigError("give an approval id (or --task to decide all of one task's pending approvals)")
    row = h.store.one("SELECT * FROM approvals WHERE id=?", a.id)
    if not row:
        raise Refused("no such approval")
    if a.action == "show":
        return emit(a, row)
    emit(a, row)
    h.decide(a.id, a.action == "approve", owner_key(), a.expires_in)
    print(f"{a.action}d (signed)")


def cmd_agents(a, h):
    if a.action == "reset":
        h.store.set_meta(f"adapter_down:{a.name}", None)
        return print(f"{a.name} marked available")
    rows = adapters.describe(adapters.load(h.project))
    for r in rows:
        r["cooling_down"] = h.store.get_meta(f"adapter_down:{r['name']}")
    emit(a, {"adapters": rows, "assignments": report.status(h)["agents"]})


def cmd_ci(a, h):
    if not a.release and not a.base:
        raise ConfigError("give --base, or --release for the cumulative plan from the baseline")
    emit(a, ci.plan(h.project, h.store, a.base, a.head, a.repo, a.tier, release=a.release))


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
    owner_key()
    print(f"restored branch references for: {report.restore(h, data)}; all work will be re-verified")


def cmd_backup(a, h):
    from .util import now
    print(h.store.backup(a.output or h.project.dir / "backups" / f"state-{now():%Y%m%dT%H%M%S}.db"))


def cmd_restore(a, h):
    from .db import check_database, restore
    problems = check_database(a.file)
    if problems:
        raise Refused("backup rejected: " + "; ".join(problems))
    signer = owner_key()
    kept = restore(h.store, a.file, h.project.id, signer.public)
    print(f"restored {a.file}; previous database kept at {kept}. Run `harness reconcile`.")


def cmd_release(a, h):
    """Read required hosted checks for an exact commit (owner-pushed); read-only, bounded by poll_seconds."""
    h.require_trust()
    sha = a.sha or (h.task(a.task)["head_sha"] if a.task else None)
    if not sha:
        raise ConfigError("give --sha or --task")
    result = hosted_ci.gate(h, sha, a.repo, a.task, force=a.force)
    emit(a, {"sha": sha, **result}, f"{result['verdict']} {sha[:12]}" +
         "".join(f"\n  {r}" for r in result["reasons"]))
    if a.task and result["verdict"] == hosted_ci.ELIGIBLE:
        h.accept(a.task)
    return EXIT_OK if result["verdict"] == hosted_ci.ELIGIBLE else EXIT_BLOCKED


def cmd_quarantine(a, h):
    if a.action == "list":
        rows = h.store.all("SELECT * FROM quarantine WHERE resolved IS NULL")
        return emit(a, rows, "\n".join(f"{r['id']}: {r['task_id']} {r['kind']}: {r['detail']}" for r in rows)
                    or "nothing quarantined")
    signer = owner_key()
    with h.store.tx() as c:
        c.execute("UPDATE quarantine SET resolved=?,resolved_by=? WHERE id=? AND resolved IS NULL",
                  (__import__("harness.util", fromlist=["iso"]).iso(), signer.fingerprint, a.id))
    h.store.event("quarantine_resolved", "owner", None, id=a.id, fingerprint=signer.fingerprint)
    print(f"quarantine {a.id} marked resolved; nothing was deleted")


def cmd_metrics(a, h):
    emit(a, report.metrics(h))


def cmd_doctor(a):
    from .executor import netns_prefix
    checks = [("python >= 3.10", sys.version_info >= (3, 10), platform.python_version()),
              ("owner key", authz.key_path().is_file(), str(authz.key_path()) if authz.key_path().is_file()
               else "missing: run `harness owner init`"),
              ("network isolation for network:false commands", True,
               "available (Linux network namespace)" if netns_prefix() else
               "NOT available on this machine: network:false is recorded but not enforced"),
              ("sqlite", True, sqlite3.sqlite_version),
              ("git", bool(shutil.which("git")), shutil.which("git") or "not found")]
    try:
        h = Harness(a.project)
        problems = h.store.integrity()
        checks.append(("project configuration", True, h.project.id))
        checks.append(("state database", not problems, "; ".join(problems) or "sound"))
        checks.append(("schema version", True, f"v{h.store.version()}"))
        checks.append(("journal mode", True, h.store.conn.execute("PRAGMA journal_mode").fetchone()[0]))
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
    s = add("migrate", cmd_migrate, "convert a master-harness tasks.json into V2 drafts", False)
    s.add_argument("source", help="path to .taskmaster/tasks/tasks.json")
    add("validate", cmd_validate, "validate configuration and dependency graph")
    s = add("owner", cmd_owner, "owner key: init (once per machine), show, rebind", False)
    s.add_argument("action", choices=["init", "show", "rebind"])
    s.add_argument("--old-key", help="rebind: path of the outgoing key file (format 1 or 2)")
    s.add_argument("--key-file", help="init: write the new key here instead of the default location")
    add("trust", cmd_trust, "owner: sign commands, policy and plan")
    add("status", cmd_status, "project status")
    add("next", cmd_next, "what is eligible and assigned")
    for name, fn, text in (("start", cmd_start, "run the orchestrator"), ("resume", cmd_resume, "unpause and run")):
        s = add(name, fn, text)
        s.add_argument("--dry-run", action="store_true")
        s.add_argument("--max-seconds", type=float, help="optional wall-time budget; live workers keep their claims "
                                                           "and `resume` continues")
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
    s = add("reassess", cmd_reassess, "targeted reassessment packet: changes, affected tasks, valid evidence")
    s.add_argument("--since", required=True)
    s.add_argument("--repo")
    s.add_argument("--output", "-o")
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
    s.add_argument("--expires-in", type=float, help="seconds")
    s.add_argument("--task", help="decide every pending approval of this task at once")
    s = add("agents", cmd_agents, "adapters and assignments")
    s.add_argument("action", choices=["list", "reset"])
    s.add_argument("name", nargs="?")
    s = add("ci", cmd_ci, "dry-run CI impact plan")
    s.add_argument("action", choices=["plan"])
    s.add_argument("--base")
    s.add_argument("--release", action="store_true", help="cumulative plan from the integration baseline")
    s.add_argument("--head", default="HEAD")
    s.add_argument("--repo")
    s.add_argument("--tier", type=int, default=2, choices=[1, 2, 3, 4])
    s = add("dashboard", cmd_dashboard, "local status page")
    s.add_argument("--port", type=int, default=8765)
    s.add_argument("--html")
    add("export", cmd_export, "portable summary").add_argument("--output", "-o")
    add("import", cmd_import, "owner: recovery from an export").add_argument("file")
    add("backup", cmd_backup, "copy the state database").add_argument("--output", "-o")
    add("restore", cmd_restore, "owner: restore a validated database backup").add_argument("file")
    s = add("release", cmd_release, "read required hosted checks for an exact commit")
    s.add_argument("action", choices=["check"])
    s.add_argument("--sha")
    s.add_argument("--task")
    s.add_argument("--repo")
    s.add_argument("--force", action="store_true", help="ignore the poll interval cache")
    s = add("quarantine", cmd_quarantine, "worktrees or processes held for inspection")
    s.add_argument("action", choices=["list", "resolve"])
    s.add_argument("id", nargs="?", type=int)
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
