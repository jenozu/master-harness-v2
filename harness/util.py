"""Shared primitives: exit codes, errors, hashing, time, paths and glob overlap."""
import datetime
import fnmatch
import hashlib
import json
import os
from pathlib import Path

EXIT_OK, EXIT_FAIL, EXIT_BLOCKED, EXIT_CONFIG, EXIT_INTERRUPTED = 0, 1, 3, 4, 5


class HarnessError(Exception):
    exit_code = EXIT_FAIL


class ConfigError(HarnessError):
    exit_code = EXIT_CONFIG


class Refused(HarnessError):
    """An operation the current policy or state does not permit."""
    exit_code = EXIT_BLOCKED


def now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def iso(dt=None) -> str:
    return (dt or now()).isoformat(timespec="microseconds")


def later(seconds: float) -> str:
    return iso(now() + datetime.timedelta(seconds=seconds))


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha(obj) -> str:
    data = obj if isinstance(obj, bytes) else (obj if isinstance(obj, str) else canonical(obj)).encode()
    return hashlib.sha256(data).hexdigest()


def file_sha(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 16), b""):
            h.update(block)
    return h.hexdigest()


def read_json(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except FileNotFoundError:
        raise ConfigError(f"{path} does not exist")
    except ValueError as e:
        raise ConfigError(f"{path} is not valid JSON: {e}")


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def pid_alive(pid) -> bool:
    """True if a process with this id exists. Unknown answers count as alive (conservative)."""
    if not pid or pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        k32 = ctypes.windll.kernel32
        handle = k32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return k32.GetLastError() == 5  # access denied means it exists
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(handle, ctypes.byref(code))
        k32.CloseHandle(handle)
        return not ok or code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def inside(root, relative) -> Path:
    """Resolve `relative` under `root`; refuse traversal, absolute paths and link/junction escapes."""
    rel = str(relative).replace("\\", "/")
    if os.path.isabs(rel) or rel.startswith("/") or ":" in rel or ".." in rel.split("/"):
        raise Refused(f"path '{relative}' must be relative and stay inside {root}")
    base = Path(os.path.realpath(root))
    target = Path(os.path.realpath(base / rel))
    if target != base and base not in target.parents:
        raise Refused(f"path '{relative}' resolves outside {root}")
    return target


def path_match(path: str, pattern: str) -> bool:
    """Repo-relative glob: ** spans folders, * stays within one. Case-insensitive."""
    return _segments(tuple(_norm(path).split("/")), tuple(_norm(pattern).split("/")))


def _norm(p: str) -> str:
    p = p.replace("\\", "/").strip("/").casefold()
    while p.startswith("./"):
        p = p[2:]
    return p


def _segments(path, pat) -> bool:
    if not pat:
        return not path
    if pat[0] == "**":
        return any(_segments(path[i:], pat[1:]) for i in range(len(path) + 1))
    return bool(path) and fnmatch.fnmatchcase(path[0], pat[0]) and _segments(path[1:], pat[1:])


def globs_overlap(a: str, b: str) -> bool:
    """Could some path match both patterns? Errs towards True when unsure."""
    x, y = tuple(_norm(a).split("/")), tuple(_norm(b).split("/"))
    seen = {}

    def walk(i, j):
        if (i, j) in seen:
            return seen[(i, j)]
        if i == len(x) and j == len(y):
            r = True
        elif i < len(x) and x[i] == "**":
            r = walk(i + 1, j) or (j < len(y) and walk(i, j + 1))
        elif j < len(y) and y[j] == "**":
            r = walk(i, j + 1) or (i < len(x) and walk(i + 1, j))
        elif i == len(x) or j == len(y):
            r = False
        else:
            r = _segment_overlap(x[i], y[j]) and walk(i + 1, j + 1)
        seen[(i, j)] = r
        return r

    return walk(0, 0)


def _segment_overlap(a: str, b: str) -> bool:
    wild_a, wild_b = any(c in a for c in "*?["), any(c in b for c in "*?[")
    if not wild_a:
        return fnmatch.fnmatchcase(a, b)
    if not wild_b:
        return fnmatch.fnmatchcase(b, a)

    def ends(s):
        first = min((s.find(c) for c in "*?[" if c in s))
        last = max(s.rfind(c) for c in "*?]")
        return s[:first], s[last + 1:]

    (pa, sa), (pb, sb) = ends(a), ends(b)
    return (pa.startswith(pb) or pb.startswith(pa)) and (sa.endswith(sb) or sb.endswith(sa))
