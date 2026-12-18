"""Git operations. No force pushes, resets, cleans or removal of work: worktrees are only ever added."""
import os
import subprocess
import threading
from pathlib import Path

from .util import HarnessError

IDENTITY = ["-c", "user.name=harness", "-c", "user.email=harness@localhost"]
# Hooks and fsmonitor are programs an agent could plant; the harness's own git calls never run them.
SAFE = ["-c", "core.quotepath=off", "-c", f"core.hooksPath={os.devnull}", "-c", "core.fsmonitor=false"]


def git(cwd, *args, check=True):
    r = subprocess.run(["git", *SAFE, *args], cwd=cwd, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        raise HarnessError(f"git {' '.join(args)} failed in {cwd}: {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout.strip() if check else r


def rev(cwd, ref="HEAD"):
    return git(cwd, "rev-parse", "--verify", f"{ref}^{{commit}}")


def tree(cwd, ref="HEAD"):
    return git(cwd, "rev-parse", f"{ref}^{{tree}}")


def is_ancestor(cwd, older, newer):
    return git(cwd, "merge-base", "--is-ancestor", older, newer, check=False).returncode == 0


def dirty_files(cwd):
    out = git(cwd, "status", "--porcelain", "--untracked-files=all", check=False).stdout
    files = [line[3:].split(" -> ")[-1].strip('"') for line in out.splitlines() if line]
    return [f for f in files if not f.startswith(".harness/")]


def changed_files(cwd, base, head):
    """Every path touched between two commits; a rename or copy reports both names."""
    out = git(cwd, "diff", "--name-status", "-M", "-z", base, head, check=True)
    parts, files, i = [p for p in out.split("\0") if p], set(), 0
    while i < len(parts):
        n = 2 if parts[i][0] in "RC" else 1
        files.update(parts[i + 1:i + 1 + n])
        i += n + 1
    return sorted(files)


def tracked(cwd, ref="HEAD"):
    """{path: blob sha} for a commit."""
    out = git(cwd, "ls-tree", "-r", "-z", ref)
    files = {}
    for entry in filter(None, out.split("\0")):
        meta, path = entry.split("\t", 1)
        files[path] = meta.split()[2]
    return files


_WORKTREES = threading.Lock()  # concurrent `git worktree add` calls race inside one repository


def ensure_worktree(repo, path, branch, base):
    with _WORKTREES:
        return _ensure_worktree(repo, path, branch, base)


def _ensure_worktree(repo, path, branch, base):
    """Create (or reuse, preserving its contents) an isolated worktree on `branch`."""
    path = Path(path)
    if (path / ".git").exists():
        current = git(path, "rev-parse", "--abbrev-ref", "HEAD")
        if current != branch:
            raise HarnessError(f"{path} is on {current}, expected {branch}; not touching it")
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    git(repo, "worktree", "prune")
    exists = git(repo, "rev-parse", "--verify", "-q", f"refs/heads/{branch}", check=False).returncode == 0
    if exists:
        git(repo, "worktree", "add", str(path), branch)
    else:
        git(repo, "worktree", "add", "-b", branch, str(path), base)
    return path


def merge_into(worktree, commit):
    """Merge a prerequisite candidate. Returns the conflicting files (and aborts) on conflict."""
    if is_ancestor(worktree, commit, "HEAD"):
        return []
    r = git(worktree, *IDENTITY, "merge", "--no-ff", "--no-edit", commit, check=False)
    if r.returncode == 0:
        return []
    conflicts = git(worktree, "diff", "--name-only", "--diff-filter=U", check=False).stdout.split()
    git(worktree, "merge", "--abort", check=False)
    return conflicts or [r.stderr.strip() or "merge failed"]
