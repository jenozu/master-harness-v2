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
