"""Git operations. No force pushes, resets, cleans or removal of work: worktrees are only ever added."""
import os
import subprocess
import threading
from pathlib import Path

from .util import FileLock, HarnessError

# The harness's own commits (prerequisite merges, mock agents) are local candidates: never signed with the
# owner's signing key, and never dependent on a signing agent being reachable.
IDENTITY = ["-c", "user.name=harness", "-c", "user.email=harness@localhost", "-c", "commit.gpgsign=false",
            "-c", "tag.gpgsign=false"]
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


# Caches that may sit ignored in a worktree without influencing which commit is verified.
IGNORED_OK = ["**/__pycache__/**", "**/*.pyc", "**/.pytest_cache/**", "**/.mypy_cache/**", "**/.ruff_cache/**",
              "**/node_modules/**", "**/.venv/**", "**/venv/**", "**/.tox/**", "**/.nox/**", "**/.cache/**",
              "**/.DS_Store", "**/Thumbs.db"]


def ignored_files(cwd, allowed=()):
    """Ignored, untracked paths in a worktree (git collapses ignored folders to `dir/`), minus allowed caches.
    An ignored file is invisible to `git status` but can still change what a check sees (D2)."""
    from .util import path_match
    out = git(cwd, "status", "--porcelain", "--ignored=traditional", "--untracked-files=all", check=False).stdout
    found = [line[3:].strip('"') for line in out.splitlines() if line.startswith("!! ")]
    patterns = IGNORED_OK + list(allowed)
    return [f for f in found if not f.startswith(".harness/") and f.rstrip("/") != ".harness"
            and not any(path_match(f.rstrip("/"), p) or path_match(f.rstrip("/") + "/x", p) for p in patterns)]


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


_WORKTREES = threading.Lock()


class WorktreeQuarantined(HarnessError):
    """An existing worktree is not where the harness left it; it is kept untouched for a person to inspect."""


def common_dir(repo):
    out = git(repo, "rev-parse", "--git-common-dir")
    path = Path(out)
    return path if path.is_absolute() else (Path(repo) / path).resolve()


def ensure_worktree(repo, path, branch, base, expected_heads=None):
    """Serialised across threads *and* processes: concurrent `git worktree add` races inside one repository."""
    with _WORKTREES, FileLock(common_dir(repo) / "harness-worktree.lock"):
        return _ensure_worktree(repo, path, branch, base, expected_heads)


def _ensure_worktree(repo, path, branch, base, expected_heads=None):
    """Create (or reuse, preserving its contents) an isolated worktree on `branch`.

    A reused worktree must be on the reserved branch and, when `expected_heads` is given, at one of those
    commits (or a descendant of the reserved base). A checkout at any other commit is quarantined."""
    path = Path(path)
    if (path / ".git").exists():
        current = git(path, "rev-parse", "--abbrev-ref", "HEAD")
        if current != branch:
            raise WorktreeQuarantined(f"{path} is on {current}, expected {branch}; not touching it")
        if expected_heads:
            head = rev(path)
            if head not in expected_heads and not any(is_ancestor(path, h, head) for h in expected_heads):
                raise WorktreeQuarantined(f"{path} is at {head[:12]}, which is not the reserved checkpoint "
                                          f"or a descendant of it; kept untouched for inspection")
        return path
    if path.exists() and any(path.iterdir()):
        raise WorktreeQuarantined(f"{path} exists but is not a git worktree; not touching it")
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
