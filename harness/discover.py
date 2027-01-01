"""Inventory an existing repository and *propose* commands. Nothing discovered is ever executed."""
import json
import re
from pathlib import Path

from . import gitops
from .util import iso

LANGUAGES = {".py": "Python", ".js": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript", ".go": "Go",
             ".rs": "Rust", ".java": "Java", ".cs": "C#", ".rb": "Ruby", ".php": "PHP", ".sh": "Shell",
             ".ps1": "PowerShell"}
SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".harness"}


def _files(root):
    r = gitops.git(root, "ls-files", "-z", check=False)
    if r.returncode == 0 and r.stdout:
        return [f for f in r.stdout.split("\0") if f]
    return [p.relative_to(root).as_posix() for p in Path(root).rglob("*")
            if p.is_file() and not SKIP & set(p.relative_to(root).parts)][:20000]


def _text(root, name):
    try:
        return (Path(root) / name).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""


def discover(root):
    root = Path(root)
    files = _files(root)
    names = {f.rsplit("/", 1)[-1] for f in files}
    languages = {}
    for f in files:
        lang = LANGUAGES.get(Path(f).suffix.lower())
        if lang:
            languages[lang] = languages.get(lang, 0) + 1
    proposed = {}

    def propose(cid, argv, source, **extra):
        proposed.setdefault(cid, {"argv": argv, "purpose": f"proposed from {source}", **extra})

    managers = [m for marker, m in [("pyproject.toml", "python"), ("requirements.txt", "pip"),
                                    ("poetry.lock", "poetry"), ("uv.lock", "uv"), ("package-lock.json", "npm"),
                                    ("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("go.mod", "go"),
                                    ("Cargo.toml", "cargo")] if marker in names]
    test_dirs = sorted({f.rsplit("/", 1)[0] for f in files
                        if re.search(r"(^|/)(tests?|__tests__|spec)/", f)})[:40]
    pyconfig = _text(root, "pyproject.toml")
    if "pytest.ini" in names or "[tool.pytest" in pyconfig or "conftest.py" in names:
        propose("test", ["{python}", "-m", "pytest", "-q"], "pytest configuration")
    elif any(re.search(r"(^|/)test_\w+\.py$", f) for f in files):
        top = next((d.split("/")[0] for d in test_dirs), ".")
        propose("test", ["{python}", "-m", "unittest", "discover", "-s", top], f"test_*.py under {top}")
    if "[tool.ruff" in pyconfig or {"ruff.toml", ".ruff.toml"} & set(files):  # root level only
        propose("lint", ["ruff", "check", "."], "ruff configuration")
    if "[tool.mypy" in pyconfig or "mypy.ini" in names:
        propose("typecheck", ["mypy", "."], "mypy configuration")
    for package in [f for f in files if f.rsplit("/", 1)[-1] == "package.json"][:10]:
        folder = package.rsplit("/", 1)[0] if "/" in package else "."
        try:
            scripts = json.loads(_text(root, package)).get("scripts", {})
        except ValueError:
            continue
        runner = "pnpm" if "pnpm-lock.yaml" in names else "yarn" if "yarn.lock" in names else "npm"
        for script in ("test", "lint", "build", "typecheck"):
            if script in scripts:
                suffix = "" if folder == "." else "-" + folder.replace("/", "-")
                propose(script + suffix, [runner, "run", script], f"{package} scripts.{script}", cwd=folder,
                        modifies_files=script == "build")
    for target in re.findall(r"^(test|lint|build|check|format)\s*:", _text(root, "Makefile"), re.M):
        propose(f"make-{target}", ["make", target], f"Makefile target {target}")

    contested = ("package.json", "pyproject.toml", "requirements.txt", "package-lock.json", "schema.prisma")
    inside_git = gitops.git(root, "rev-parse", "--git-dir", check=False).returncode == 0

    def git_list(*args):
        return gitops.git(root, *args, check=False).stdout.splitlines() if inside_git else []

    return {
        "generated": iso(), "files": len(files), "languages": languages, "package_managers": managers,
        "lockfiles": [f for f in files if re.search(r"(lock\.json|lock\.yaml|\.lock|requirements.*\.txt)$", f)],
        "entry_points": [f for f in files if re.search(r"(^|/)(main|app|server|index|__main__|manage)\.\w+$", f)][:40],
        "test_directories": test_dirs,
        "documentation": [f for f in files if f.lower().endswith(".md")][:60],
        "agent_instructions": [f for f in files if f.rsplit("/", 1)[-1] in ("AGENTS.md", "CLAUDE.md")],
        "roadmaps": [f for f in files if re.search(r"(?i)(roadmap|checklist|prd|plan)[^/]*\.md$", f)][:30],
        "ci_workflows": [f for f in files if f.startswith(".github/workflows/")],
        "shared_files": [f for f in files if f.rsplit("/", 1)[-1] in contested or f.startswith(".github/")][:60],
        "migrations": [f for f in files if "migrations/" in f][:40],
        "environment": [f for f in files if re.search(r"(^|/)\.env(\.example|\.sample)$|\.nvmrc$|\.python-version$", f)],
        "branches": git_list("branch", "--format=%(refname:short)"),
        "worktrees": [w[9:] for w in git_list("worktree", "list", "--porcelain") if w.startswith("worktree ")],
        "proposed_commands": proposed,
    }


def plan_from_markdown(text, source):
    """Draft a plan from a roadmap/checklist: headings become phases, open boxes become tasks."""
    phases, tasks, done, phase, previous = [], [], [], None, None
    for number, line in enumerate(text.splitlines(), 1):
        heading = re.match(r"^#{2,3}\s+(.*)", line)
        if heading:
            phase = {"id": str(len(phases) + 1), "name": heading[1].strip(), "depends_on": [], "_used": False}
            phases.append(phase)
            continue
        item = re.match(r"^\s{0,3}[-*]\s+\[([ xX])\]\s+(.*)", line)
        if not item:
            continue
        if phase is None:
            phase = {"id": "1", "name": "Imported", "depends_on": [], "_used": False}
            phases.append(phase)
        if item[1] != " ":
            done.append({"line": number, "title": item[2].strip()})
            continue
        if not phase["_used"]:
            phase["depends_on"] = [previous] if previous else []
            phase["_used"], previous = True, phase["id"]
        tasks.append({"id": f"T{len(tasks) + 1:03d}", "phase": phase["id"], "title": item[2].strip(),
                      "objective": item[2].strip(), "type": "HUMAN", "sources": [f"{source}:{number}"]})
    return {"phases": [{k: v for k, v in p.items() if k != "_used"} for p in phases if p["_used"]],
            "tasks": tasks, "imported_as_done_unverified": done,
            "review_me": "Draft. Every task starts as HUMAN so nothing runs until you (or a planning agent) set "
                         "type, files, verify and dependencies, then run `harness trust`."}


PLANNING_PACKET = """# Planning assignment

Turn the source documents into `.harness/plan.json` (schema: docs/TASK_SCHEMA.md of the harness).

Sources: {sources}
Repository inventory: `.harness/inventory.json` (do not rediscover the repository).
Approved command ids: {commands}

Rules: deterministic work is SCRIPT; give each AGENT task a narrow `files` scope and `verify` commands; use
`depends_on` kinds implemented/verified/accepted only where real; put `approvals` on restricted operations and
use HUMAN only for what truly needs the owner. Do not add commands to the manifest without saying so.
Finish by running `harness validate`. The owner reviews and runs `harness trust`.
"""


def _v1_command(entry):
    """A master-harness check/verify entry (argv list or {"cmd": [...], ...}) -> V2 manifest command."""
    if isinstance(entry, list):
        entry = {"cmd": entry}
    if not isinstance(entry, dict) or not isinstance(entry.get("cmd"), list) or not entry["cmd"]:
        return None
    cmd = {"argv": [str(a) for a in entry["cmd"]], "purpose": "imported from master-harness"}
    if entry.get("cwd"):
        cmd["cwd"] = str(entry["cwd"])
    if "expect" in entry:
        cmd["expect"] = entry["expect"] if isinstance(entry["expect"], list) else [entry["expect"]]
    if entry.get("timeout"):
        cmd["timeout"] = entry["timeout"]
    if cmd["argv"][0] in ("python", "python3"):
        cmd["argv"][0] = "{python}"
    return cmd


def plan_from_v1(data, source):
    """Convert a master-harness `.taskmaster/tasks/tasks.json` (Task Master format) into a V2 draft.

    Nothing is executed or trusted. Finished V1 tasks are listed as done-but-unverified (V2 re-verifies
    instead of believing an old status). Check commands are proposed for review; problems the converter
    cannot decide (file scopes, free-text test strategies) are listed in `review_needed`.
    """
    from .config import command_problems
    tag = data.get("master") or next((v for v in data.values() if isinstance(v, dict) and "tasks" in v), None)
    if not tag:
        raise ValueError("no task list found (expected {\"master\": {\"tasks\": [...]}})")
    meta = tag.get("metadata", {})
    phases = [{"id": str(p["id"]), "name": p.get("name", str(p["id"])), "depends_on": []}
              for p in meta.get("phases", []) if "id" in p] or [{"id": "0", "name": "Imported", "depends_on": []}]
    for prev, p in zip(phases, phases[1:]):
        p["depends_on"] = [prev["id"]]
    known = {p["id"] for p in phases}
    tasks, done, commands, review = [], [], {}, []

    def tid(ref, parent=None):
        ref = str(ref)
        return f"T{parent}.{ref}" if parent is not None and "." not in ref else f"T{ref}"

    def convert(t, parent=None, phase=None):
        my_id = tid(t["id"], parent)
        status = t.get("status", "pending")
        title = t.get("title", my_id)
        if status in ("done", "cancelled"):
            done.append({"id": my_id, "title": title, "v1_status": status,
                         "phase": str(t.get("phase", phase if phase is not None else phases[0]["id"]))})
            for sub in t.get("subtasks", []):
                convert(sub, parent=t["id"], phase=phase)
            return
        ph = str(t.get("phase", phase if phase is not None else phases[0]["id"]))
        if ph not in known:
            review.append(f"{my_id}: phase {ph} is not in metadata.phases; set a phase")
            ph = phases[0]["id"]
        deps = [tid(d, parent) for d in t.get("dependencies", [])]
        verify = []
        for i, entry in enumerate(t.get("check") or t.get("verify") or []):
            cmd = _v1_command(entry)
            if cmd is None:
                review.append(f"{my_id}: check entry {i} is not an argument list; not imported")
                continue
            cid = f"{my_id.lower().replace('.', '-')}-{i + 1}"
            problems = command_problems(cid, cmd)
            if problems:
                review.append(f"{my_id}: proposed command {cid} would be refused: {'; '.join(problems)}")
            commands[cid] = cmd
            verify.append(cid)
        if t.get("human"):
            kind = "HUMAN"
        elif t.get("runner") == "script":
            kind = "SCRIPT"
        else:
            kind = "AGENT"
        task = {"id": my_id, "phase": ph, "title": title, "type": kind,
                "objective": t.get("description", "") or title, "scope": t.get("details", ""),
                "acceptance": [t["testStrategy"]] if t.get("testStrategy") else [],
                "depends_on": deps, "verify": verify, "review": bool(t.get("review")),
                "complexity": "complex" if (t.get("complexity") or 0) >= 7 else "standard",
                "sources": [f"{source}#{t['id']}" if parent is None else f"{source}#{parent}.{t['id']}"]}
        if kind in ("AGENT",):
            task["files"] = ["**"]
            review.append(f"{my_id}: narrow the files scope (imported as '**', which serialises it with everything)")
            if not verify and not task["review"]:
                task["review"] = True
                review.append(f"{my_id}: no runnable verify command; imported with review=true. testStrategy: "
                              f"{t.get('testStrategy', '(none)')!r}")
        if kind == "SCRIPT" and not verify:
            task["type"] = "HUMAN"
            review.append(f"{my_id}: script task without importable check commands; imported as HUMAN")
        tasks.append(task)
        for sub in t.get("subtasks", []):
            convert(sub, parent=t["id"], phase=ph)

    for t in tag.get("tasks", []):
        convert(t)
    # QA03-F04: no prerequisite is ever dropped. A prerequisite that V1 marked done, cancelled, or that does not
    # exist becomes a blocking HUMAN placeholder with the same id; dependents wait until the owner resolves it
    # (re-verify the done work, decide about the cancelled one, or fix the reference) or edits the draft.
    open_ids = {t["id"] for t in tasks}
    by_id = {d["id"]: d for d in done}
    referenced = {d for t in tasks for d in t["depends_on"]}
    missing = []
    for ref in sorted(referenced - open_ids):
        prior = by_id.get(ref)
        ph = prior["phase"] if prior and prior["phase"] in known else phases[0]["id"]
        if prior and prior["v1_status"] == "done":
            title, why = f"Confirm V1 work still holds: {prior['title']}", "completed in V1 but not re-verified"
        elif prior:
            title, why = f"Decide about cancelled V1 prerequisite: {prior['title']}", "cancelled in V1"
        else:
            title, why = f"Resolve missing V1 reference {ref}", "referenced by a task but absent from the V1 file"
            missing.append(ref)
        dependents = sorted(t["id"] for t in tasks if ref in t["depends_on"])
        tasks.append({"id": ref, "phase": ph, "title": title, "type": "HUMAN",
                      "objective": f"{ref} is a prerequisite of {', '.join(dependents)} ({why}). Approve once it is "
                                   "satisfied, or edit the draft to remove the dependency deliberately.",
                      "depends_on": [], "migration_placeholder": why})
        review.append(f"{ref}: {why}; kept as a blocking placeholder for {', '.join(dependents)}")
    for d in done:
        d["placeholder"] = d["id"] in referenced
    return {"plan": {"phases": phases, "tasks": tasks},
            "commands": {"commands": commands},
            "imported_as_done_unverified": [d for d in done if d["v1_status"] == "done"],
            "imported_as_cancelled": [d for d in done if d["v1_status"] == "cancelled"],
            "missing_references": missing, "review_needed": review,
            "project": meta.get("project", ""), "goal": meta.get("goal", ""),
            "review_me": "Draft converted from master-harness. Nothing was run or trusted. Review plan.draft.json and "
                         "commands.proposed.json, copy what you approve, then run `harness validate` and `harness trust`."}
