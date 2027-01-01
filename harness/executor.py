"""Layer D: run approved commands without a shell and record immutable evidence.

Remediation (SEC-03, SEC-05, SEC-07, COR-07, COR-11):
- the resolved executable must equal the one the owner trusted; PATH is stripped of relative and
  project-controlled folders;
- script files a command runs are pinned by content hash at trust time;
- git inside a command cannot use credential helpers, ssh or askpass, and every push URL is rewritten
  to an unusable scheme, so a command cannot publish;
- network: false is enforced with a Linux network namespace when the kernel allows it, and the run
  record says whether it was enforced (policy "required" fails closed when it cannot be);
- high-risk commands (network or credentials) need an owner authorization for that command id;
- each finished run carries a digest that is also written to the hash-chained event log;
- the child process group is recorded before waiting, and restart recovery never marks a run whose
  group is still alive as finished;
- a newer clean run that failed or timed out on the same inputs withdraws an older pass from reuse and from
  acceptance; both records are kept.
"""
import json
import os
import platform
import re
import shutil
import signal
import string
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from . import gitops
from .util import (Refused, canonical, file_sha, identity_alive, inside, iso, path_match, pid_alive,
                   process_start, sha)

BASE_ENV = ("PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "TEMP", "TMP", "TMPDIR",
            "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "LANG", "LC_ALL",
            "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE")
LOCKFILES = ("requirements*.txt", "poetry.lock", "uv.lock", "Pipfile.lock", "package-lock.json",
             "pnpm-lock.yaml", "yarn.lock", "pyproject.toml", "package.json", "Cargo.lock", "go.sum")
SECRET_PATTERNS = re.compile(
    r"(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}"
    r"|xox[abprs]-[A-Za-z0-9-]{10,}|(?i:bearer )[A-Za-z0-9._~+/-]{16,}=*"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)"
    r"|(?i:(?:password|passwd|secret|token|api[_-]?key)\s*[=:]\s*)[^\s'\"]{6,})")
SECRET_NAME = re.compile(r"(?i)(token|secret|passw|api[_-]?key|private[_-]?key|credential|auth)")
PASSED, FAILED, TIMEOUT, CANCELLED, INTERRUPTED, INFRA = (
    "PASSED", "FAILED", "TIMEOUT", "CANCELLED", "INTERRUPTED", "INFRA_ERROR")
SCRIPT_EXT = (".py", ".js", ".mjs", ".cjs", ".ts", ".sh", ".ps1", ".rb", ".pl", ".php", ".bat", ".cmd")
INTERPRETERS = {"{python}", "python", "python3", "py", "node", "deno", "bun", "ruby", "perl", "php"}
PUSH_DISABLED = "harness-push-disabled://blocked/"
PUSH_PREFIXES = ["", "https://", "http://", "ssh://", "git://", "git@", "file://", "/", ".", "~"] + \
    [f"{d}:" for d in string.ascii_uppercase] + [f"{d}:" for d in string.ascii_lowercase] + ["\\\\"]


def known_secrets(extra=()):
    """Values in this process's environment that look like credentials, for redaction."""
    found = [v for k, v in os.environ.items() if SECRET_NAME.search(k) and len(v) >= 8]
    return sorted(set(found) | {s for s in extra if s and len(s) >= 4}, key=len, reverse=True)


def redact(text, secrets):
    for s in secrets:
        text = text.replace(s, "[REDACTED]")
    return SECRET_PATTERNS.sub("[REDACTED]", text)


def redact_obj(obj, secrets=None):
    """Redact every string in a JSON-like structure (handoffs, exports, reports)."""
    secrets = known_secrets() if secrets is None else secrets
    if isinstance(obj, str):
        return redact(obj, secrets)
    if isinstance(obj, list):
        return [redact_obj(x, secrets) for x in obj]
    if isinstance(obj, dict):
        return {k: redact_obj(v, secrets) for k, v in obj.items()}
    return obj


def git_isolation():
    """Environment that stops git (run by a command or an agent) from authenticating or pushing."""
    # Signing with the owner's key is a credential use too (found by running the harness on itself).
    pairs = [("credential.helper", ""), ("core.askPass", ""), ("core.sshCommand", "harness-ssh-disabled"),
             ("commit.gpgsign", "false"), ("tag.gpgsign", "false"), ("gpg.program", "harness-signing-disabled"),
             ("gpg.ssh.program", "harness-signing-disabled"), ("gpg.x509.program", "harness-signing-disabled")]
    pairs += [(f"url.{PUSH_DISABLED}.pushInsteadOf", p) for p in PUSH_PREFIXES]
    env = {"GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "harness-askpass-disabled",
           "SSH_ASKPASS": "harness-askpass-disabled", "GIT_SSH": "harness-ssh-disabled",
           "GIT_SSH_COMMAND": "harness-ssh-disabled", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_CONFIG_COUNT": str(len(pairs))}
    for i, (k, v) in enumerate(pairs):
        env[f"GIT_CONFIG_KEY_{i}"], env[f"GIT_CONFIG_VALUE_{i}"] = k, v
    return env


def safe_path(value, forbidden=()):
    """PATH without empty, relative or project-controlled entries (a planted `pytest` cannot win)."""
    keep = []
    bad = [os.path.realpath(f) for f in forbidden]
    for entry in (value or "").split(os.pathsep):
        if not entry or not os.path.isabs(entry):
            continue
        real = os.path.realpath(entry)
        if any(real == b or real.startswith(b + os.sep) for b in bad):
            continue
        keep.append(entry)
    return os.pathsep.join(keep)


def environment(command, extra, forbidden_paths=(), scratch=None, isolate_home=False):
    env = {k: v for k, v in os.environ.items() if k.upper() in BASE_ENV}
    secrets = []
    for name in command["env_passthrough"]:
        if name in os.environ:
            env[name] = os.environ[name]
            if len(os.environ[name]) >= 4:
                secrets.append(os.environ[name])
    for key in list(env):
        if key.upper() == "PATH":
            env[key] = safe_path(env[key], forbidden_paths)
    if isolate_home and scratch and not command["requires_credentials"]:
        for key in ("HOME", "USERPROFILE", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
            env[key] = str(scratch)
    env.update(git_isolation())
    env.update({k: str(v) for k, v in command["env"].items()})
    env.update(extra or {})
    env.setdefault("CI", "1")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env, known_secrets(secrets)


def resolve(command, cwd, path_env=None):
    """argv[0] -> absolute executable, or None when it is not installed."""
    first = command["argv"][0]
    if first in ("{python}", "python", "python3"):
        return sys.executable
    if "/" in first or "\\" in first:
        p = inside(cwd, first)
        return str(p) if p.is_file() else None
    return shutil.which(first, path=path_env if path_env is not None else safe_path(os.environ.get("PATH", "")))


# Interpreter options that take a value (the value is not the script), and options that load extra code.
SUBCOMMANDS = {"deno": {"run", "test", "task"}, "bun": {"run", "test"}}
VALUE_OPTS = {"python": {"-W", "-X", "--check-hash-based-pycs"}, "php": {"-d", "-c", "-z"},
              "node": {"-r", "--require", "--import", "--loader", "--experimental-loader", "-C", "--conditions",
                       "--env-file", "--input-type", "--title", "--max-old-space-size", "--inspect-port",
                       "--stack-size", "--redirect-warnings"},
              "ruby": {"-r", "-I"}, "perl": {"-I", "-M"}, "deno": {"--config", "--import-map"}, "bun": {"-r", "--preload"}}
PRELOAD_OPTS = {"node": {"-r", "--require", "--import", "--loader", "--experimental-loader"},
                "bun": {"-r", "--preload"}, "ruby": {"-r"}}


def interpreter(first):
    """Normalised interpreter name for argv[0] (python3.13 -> python, py -> python), or None."""
    if first == "{python}":
        return "python"
    name = re.sub(r"\.(exe|cmd|bat)$", "", first.replace("\\", "/").rsplit("/", 1)[-1].lower())
    if re.match(r"^(python|pypy|py$|pythonw)", name):
        return "python"
    name = re.sub(r"[\d.]+(-\w+)?$", "", name) or name
    name = {"nodejs": "node"}.get(name, name)
    return name if name in {"node", "deno", "bun", "ruby", "perl", "php"} else None


def _relative(arg):
    a = arg.replace("\\", "/")
    return bool(a) and not os.path.isabs(a) and ":" not in a and ".." not in a.split("/")


def _norm_rel(arg):
    """'sub/../check.py' -> 'check.py'; None when it leaves the repository."""
    import posixpath
    a = posixpath.normpath(arg.replace("\\", "/"))
    return None if a.startswith("..") or os.path.isabs(a) or ":" in a else a


def script_files(command, root=None):
    """Repo-relative files a command executes, pinned by hash at trust time unless pin_scripts is false.

    Covers: a relative program path; an interpreter's script argument (after any options, including options
    that take a value); preload files (`node --require x.js`); and `-m module` when the module is a file of
    the repository (`root` given). Paths are included even when they do not exist yet, so a missing trusted
    copy is detected."""
    found = list(command["pinned_files"])
    if command.get("pin_scripts") is False:
        return sorted(set(f.replace("\\", "/") for f in found))
    argv = command["argv"]
    first = argv[0]
    kind = interpreter(first)
    if kind is None:
        if ("/" in first or "\\" in first) and _norm_rel(first):
            found.append(_norm_rel(first))
        return sorted(set(f.replace("\\", "/") for f in found))
    i = 1
    while i < len(argv):
        arg = argv[i]
        if arg == "--":
            if i + 1 < len(argv) and _relative(argv[i + 1]):
                found.append(argv[i + 1])
            break
        if arg in ("-c", "-e", "--eval", "-p", "--print"):
            break
        if kind == "python" and arg.startswith("-m"):
            module = arg[2:] or (argv[i + 1] if i + 1 < len(argv) else "")
            parts = module.split(".")
            cands = [f"{'/'.join(parts)}.py", f"{'/'.join(parts)}/__main__.py"]
            cands += ["/".join(parts[:k]) + "/__init__.py" for k in range(1, len(parts) + 1)]
            for cand in cands:
                if root is not None and _relative(cand) and (Path(root) / cand).is_file():
                    found.append(cand)
            break
        if arg in SUBCOMMANDS.get(kind, ()) and i == 1:
            i += 1
            continue
        if arg in PRELOAD_OPTS.get(kind, ()):
            if i + 1 < len(argv) and _relative(argv[i + 1]) and not argv[i + 1].startswith("-"):
                found.append(argv[i + 1])
            i += 2
            continue
        if arg in VALUE_OPTS.get(kind, ()):
            i += 2
            continue
        if arg.startswith("-"):
            i += 1
            continue
        rel = _norm_rel(arg)
        if rel:  # the script, whatever its extension
            found.append(rel)
        break
    return sorted(set(f.replace("\\", "/") for f in found))


def is_python_script(command):
    """`<python> [options] script.py ...` (not `-m`, not `-c`)."""
    argv = command["argv"]
    if interpreter(argv[0]) != "python":
        return False
    i = 1
    while i < len(argv):
        a = argv[i]
        if a.startswith("-m") or a in ("-c", "--"):
            return a == "--"
        if a in VALUE_OPTS["python"]:
            i += 2
            continue
        if a.startswith("-"):
            i += 1
            continue
        return True
    return False


def python_safe_flag(command, exe):
    """Run a Python *script* without its own folder first on sys.path (D4): a committed `pathlib.py` beside a
    pinned script must not replace the stdlib module. On by default; `"safe_path": false` turns it off for
    scripts that import their own siblings (Django's manage.py, runtests.py)."""
    if not command.get("safe_path", True) or not is_python_script(command):
        return [], {}
    env = {"PYTHONSAFEPATH": "1"}  # honoured by any Python >= 3.11 the command runs
    version = _python_version(exe)
    if version is None:
        return [], env
    return (["-P"] if version >= (3, 11) else ["-I"]), env


_PY_VERSIONS = {}


def _python_version(exe):
    """(major, minor) of a Python executable; probed once by the harness itself (not a manifest command)."""
    if not exe:
        return None
    real = os.path.normcase(os.path.realpath(exe))
    if real == os.path.normcase(os.path.realpath(sys.executable)):
        return sys.version_info[:2]
    if real not in _PY_VERSIONS:
        try:
            r = subprocess.run([exe, "-I", "-c", "import sys; print(sys.version_info[0], sys.version_info[1])"],
                               capture_output=True, text=True, timeout=20)
            major, minor = map(int, r.stdout.split()[:2])
            _PY_VERSIONS[real] = (major, minor)
        except (OSError, ValueError, subprocess.SubprocessError):
            _PY_VERSIONS[real] = None
    return _PY_VERSIONS[real]


def _normalized_sha(path):
    return sha(Path(path).read_bytes().replace(b"\r\n", b"\n"))


def pin_hashes(command, control_root):
    out = {}
    for rel in script_files(command, control_root):
        try:
            p = inside(control_root, rel)
        except Refused:
            continue
        if p.is_file():
            out[rel] = _normalized_sha(p)
    return out


def definition_hash(command):
    return sha(command)


_NETNS = None


def netns_prefix():
    """argv prefix that runs a program without network access (private loopback only), or None when this
    machine cannot create an unprivileged network namespace."""
    global _NETNS
    if _NETNS is None:
        _NETNS = []
        exe = shutil.which("unshare") if platform.system() == "Linux" else None
        helper = str(Path(__file__).with_name("netns_exec.py"))
        probe = "import socket; s = socket.socket(); s.bind(('127.0.0.1', 0)); s.listen(1)"
        if exe:
            for flags in (["--net", "--map-current-user", "--keep-caps"], ["--net", "--map-current-user"], ["-rn"]):
                prefix = [exe, *flags, "--", sys.executable, "-I", helper]
                try:
                    r = subprocess.run([*prefix, sys.executable, "-c", probe], capture_output=True, timeout=10)
                except (OSError, subprocess.SubprocessError):
                    continue
                if r.returncode == 0:
                    _NETNS = prefix
                    break
    return _NETNS or None


def evidence_key(project, command_id, checkpoints, worktrees, exact):
    """Everything a result depends on. Equal keys mean an earlier pass is still applicable.

    With `exact` (final acceptance) or no declared inputs, the whole commit tree counts;
    otherwise only the files matching `inputs` plus dependency lockfiles.
    """
    parts = key_parts(project, command_id, checkpoints, worktrees, exact, digest=False)
    return sha(parts)


KEY_POLICY = 3  # v3 (IM.02-R2): missing/incomplete component maps count the whole tree; temp-dir variables count
# Files whose effect cannot be bounded by a path map (shared build/test/compiler configuration): a scoped
# command's key always covers them, as well as every unmapped non-documentation file.
CONFIG_FILES = ["**/tsconfig*.json", "**/jsconfig*.json", "**/*.config.js", "**/*.config.cjs", "**/*.config.mjs",
                "**/*.config.ts", "**/setup.cfg", "**/setup.py", "**/tox.ini", "**/pytest.ini", "**/conftest.py",
                "**/.babelrc*", "**/.eslintrc*", "**/.npmrc", "**/.nvmrc", "**/.python-version", "**/*.toml",
                "**/*.ini", "**/*.cfg", "**/*.yaml", "**/*.yml", "**/Makefile", "**/Dockerfile", "**/.env*",
                "**/*.gradle", "**/pom.xml", "**/*.csproj", "**/go.mod", "**/Cargo.toml"]
_EXE_HASH = {}


def dependency_closure(project, command_id):
    """Components whose checks include this command, plus everything they transitively depend on."""
    home = [n for n, c in project.components.items()
            if command_id in c.get("checks", []) + c.get("integration_checks", [])]
    closure, frontier = set(home), list(home)
    while frontier:
        for dep in project.components.get(frontier.pop(), {}).get("depends_on", []):
            if dep not in closure:
                closure.add(dep)
                frontier.append(dep)
    return closure


def repo_components(project, repo):
    """Components whose paths describe files of `repo`. With several repositories, a component that does not
    name one is ambiguous, so it describes none."""
    single = len(project.repos) == 1
    return {n: c for n, c in project.components.items()
            if c.get("repository") == repo or (single and not c.get("repository"))}


def map_uncertain(project, command_id, repo):
    """True when the component map cannot bound what this command reads in `repo` (QA02-F2): no map for the
    repository, no component lists the command, or a component in its closure declares no paths."""
    closure = dependency_closure(project, command_id)
    return (not repo_components(project, repo) or not closure
            or any(not project.components.get(n, {}).get("paths") for n in closure))


def relevant(project, command_id, path, repo):
    """Does `path` belong in a scoped command's evidence key? Conservative: anything not provably unrelated."""
    from .ci import BROAD, DOCS
    command = project.commands[command_id]
    name = path.rsplit("/", 1)[-1]
    if any(path_match(path, g) for g in command["inputs"]) or any(path_match(name, g) for g in LOCKFILES):
        return True
    if any(path_match(path, g) for g in BROAD + CONFIG_FILES + project.ci.get("broad_paths", [])):
        return True
    if map_uncertain(project, command_id, repo):
        return True  # dependency impact is unknown: fingerprint the whole tree
    owners = [n for n, c in repo_components(project, repo).items()
              if any(path_match(path, g) for g in c.get("paths", []))]
    if owners:
        return bool(set(owners) & dependency_closure(project, command_id))
    docs = project.ci.get("docs_paths", DOCS)
    return not any(path_match(path, g) for g in docs)  # unmapped: impact unknown, so it counts


def _file_identity(path):
    """sha256 of a program file, cached by (path, size, mtime); None when it cannot be read."""
    try:
        st = os.stat(path)
        key = (os.path.realpath(path), st.st_size, st.st_mtime_ns)
        if key not in _EXE_HASH:
            _EXE_HASH[key] = file_sha(path)
        return _EXE_HASH[key]
    except OSError:
        return None


def environment_identity(project, command, cwd):
    """The effective execution environment a result depends on (QA02-F3): inherited variables the process
    actually receives, the command's own variables and passed-through values (hashed), isolation policy, and
    the identity of the executable and declared toolchain programs. Returns (parts, complete)."""
    # A temp-dir variable the command sets itself replaces the inherited one, which then has no effect.
    inherited = {k: os.environ[k] for k in sorted(os.environ) if k.upper() in BASE_ENV
                 and not (k.upper() in ("TEMP", "TMP", "TMPDIR") and k in command["env"])}
    complete = True
    path_env = safe_path(os.environ.get("PATH", ""), [str(project.root)])
    exe = resolve(command, cwd, path_env) if Path(cwd).is_dir() else None
    tools = {"argv0": "missing"}  # a missing program cannot pass, so its absence is a stable identity
    if exe:
        tools["argv0"] = _file_identity(exe)
        complete = tools["argv0"] is not None
    for name in command.get("toolchain", []):
        program = shutil.which(name, path=path_env)
        tools[name] = _file_identity(program) if program else None
        complete = complete and tools[name] is not None
    if exe and interpreter(command["argv"][0]) == "python":
        tools["python_version"] = ".".join(map(str, _python_version(exe) or ("?",)))
    return {"inherited": {k: sha(v)[:16] for k, v in inherited.items()},
            "command_env": command["env"], "passthrough": {n: sha(os.environ.get(n, ""))[:16]
                                                           for n in command["env_passthrough"]},
            "policy": {"isolate_home": bool(project.security.get("isolate_home")),
                       "network_isolation": project.security.get("network_isolation", "best-effort")},
            "tools": tools}, complete


def scope(project, command_id, repos, exact):
    """How much of each checkout the evidence key covers."""
    if exact:
        return "exact-commit"
    if project.commands[command_id]["inputs"] and not any(map_uncertain(project, command_id, r) for r in repos):
        return "declared-inputs"
    return "whole-tree"


def key_parts(project, command_id, checkpoints, worktrees, exact, digest=True):
    """The evidence key's components (policy v3). With `digest`, each component is reduced to a short hash so it
    can be stored with a run and compared later to explain *why* evidence was invalidated."""
    command = project.commands[command_id]
    content = {}
    for repo, commit in checkpoints.items():
        cwd = worktrees[repo]
        if exact:
            content[repo] = commit
        elif not command["inputs"]:
            content[repo] = gitops.tree(cwd, commit)
        else:
            files = gitops.tracked(cwd, commit, with_mode=True)
            content[repo] = {p: b for p, b in files.items() if relevant(project, command_id, p, repo)}
    primary = worktrees.get(command["repository"]) or next(iter(worktrees.values()))
    env, complete = environment_identity(project, command, inside(primary, command["cwd"]))
    if not complete:  # unknown environment: never reusable (conservative fallback)
        env["unverifiable"] = uuid.uuid4().hex
    parts = {"policy": KEY_POLICY, "command": command_id, "definition": definition_hash(command), "content": content,
             "platform": [platform.system(), platform.machine()], "python": platform.python_version(),
             "env": env, "closure": sorted(dependency_closure(project, command_id))}
    if not digest:
        return parts
    out = {k: sha(v)[:16] for k, v in parts.items()}
    out["policy"] = KEY_POLICY
    out["env_parts"] = {k: sha(v)[:16] for k, v in env.items()}
    out["env_vars"] = env["inherited"]
    out["tools"] = env["tools"]
    out["scope"] = scope(project, command_id, checkpoints, exact)
    out["content_files"] = {repo: (sorted(c) if isinstance(c, dict) else None) for repo, c in content.items()}
    return out


def run_digest(row):
    record = row["record"] if isinstance(row["record"], str) else canonical(row["record"])
    return sha([row["id"], row["task_id"], row["command_id"], row["key"], row["status"], row["checkpoints"],
                row["dirty"], row["exit_code"], record])


def _kill_tree(proc):
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    try:
        proc.kill()
    except OSError:
        pass


def group_alive(pgid, start=None):
    """Does the process group a run started still have members?"""
    if not pgid:
        return False
    if os.name == "nt":
        return identity_alive(pgid, start)
    try:
        os.killpg(int(pgid), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _pump(stream, path, secrets, limit):
    written = 0
    with open(path, "w", encoding="utf-8", newline="\n") as out:
        for raw in iter(lambda: stream.readline(65536), b""):
            line = redact(raw.decode("utf-8", "replace").replace("\r\n", "\n"), secrets)
            if written < limit:
                out.write(line)
                out.flush()
                written += len(line)
                if written >= limit:
                    out.write("\n[log limit reached; output discarded]\n")
    stream.close()


def pump_to(stream, path, secrets, limit):
    """Start a redacting log writer thread (shared by commands and agent adapters)."""
    t = threading.Thread(target=_pump, args=(stream, path, secrets, limit), daemon=True)
    t.start()
    return t


class Executor:
    def __init__(self, project, store):
        self.project, self.store = project, store
        self.runs_dir = project.dir / "runs"
        self.trust = {}               # {"executables": {cid: path}, "pins": {cid: {rel: sha}}} set by Harness
        self.authorize = lambda operation, target: False  # set by Harness

    @property
    def policy(self):
        return self.project.config.get("security", {})

    def check_command(self, command_id, command, primary, cwd):
        """Refuse a command whose executable, pinned scripts or risk level differ from what was trusted."""
        if (command["network"] or command["requires_credentials"]) and \
                not self.authorize("run-command", command_id):
            raise Refused(f"command '{command_id}' uses network or credentials and needs an owner "
                          f"authorization (operation run-command, target {command_id})")
        pins = self.trust.get("pins", {}).get(command_id)
        if pins is None and self.trust:
            raise Refused(f"command '{command_id}' was not part of the trusted manifest")
        for rel, digest in (pins or {}).items():
            here = inside(primary, rel)
            if not here.is_file() or _normalized_sha(here) != digest:
                raise Refused(f"pinned script '{rel}' differs from the trusted copy; command not run")
        control = self.project.repo_path(command["repository"]) if command["repository"] else \
            self.project.repo_path(next(iter(self.project.repos)))
        for rel in script_files(command, control):
            if rel not in (pins or {}) and self.trust:
                raise Refused(f"script '{rel}' of command '{command_id}' has no trusted copy; re-trust")
        trusted_exe = self.trust.get("executables", {}).get(command_id)
        forbidden = [str(self.project.root), *[str(p) for p in self.project.extra_forbidden_paths()], str(primary)]
        exe = resolve(command, cwd, safe_path(os.environ.get("PATH", ""), forbidden)) if cwd.is_dir() else None
        if trusted_exe and exe and os.path.normcase(os.path.realpath(exe)) != os.path.normcase(trusted_exe):
            raise Refused(f"command '{command_id}' now resolves to {exe}, not the trusted {trusted_exe}")
        return exe, forbidden

    def run(self, command_id, worktrees, task_id=None, exact=False, reuse=True, extra_env=None, checkout="other"):
        """Run one manifest command. `worktrees` maps repository name -> checkout; the first is primary."""
        if command_id not in self.project.commands:
            raise Refused(f"command '{command_id}' is not in the approved manifest")
        command = self.project.commands[command_id]
        repo = command["repository"] or next(iter(worktrees))
        if repo not in worktrees:
            raise Refused(f"command '{command_id}' needs repository '{repo}', which this task does not check out")
        primary = worktrees[repo]
        cwd = inside(primary, command["cwd"])
        exe, forbidden = self.check_command(command_id, command, primary, cwd)
        checkpoints = {repo: gitops.rev(path) for repo, path in worktrees.items()}
        dirty = any(gitops.dirty_files(path) for path in worktrees.values())
        key = evidence_key(self.project, command_id, checkpoints, worktrees, exact)
        # The same inputs whatever the scope: lets a failure in one scope withdraw a pass recorded in another.
        self._inputs_key = evidence_key(self.project, command_id, checkpoints, worktrees, False) if exact else key
        self._parts = key_parts(self.project, command_id, checkpoints, worktrees, exact)
        if reuse and not dirty and not command["modifies_files"] and checkout == "verification":
            prior = self.reusable(key, self._inputs_key)
            if prior:
                self.store.event("evidence_reused", task_id=task_id, run=prior["id"], command=command_id,
                                 checkpoints=checkpoints)
                return {**prior, "reused": True, "applied_to": checkpoints}
        attempts = 0
        while True:
            attempts += 1
            result = self._once(command_id, command, cwd, worktrees, checkpoints, dirty, key, task_id,
                                attempts, extra_env, exe, forbidden, checkout)
            retryable = result["status"] in (TIMEOUT, INFRA) and attempts <= command["retries"]
            if not retryable:
                return result

    def _once(self, command_id, command, cwd, worktrees, checkpoints, dirty, key, task_id, attempt, extra_env,
              exe, forbidden, checkout="other"):
        started = iso()
        record = {"argv": command["argv"], "cwd": command["cwd"], "attempt": attempt, "checkout": checkout,
                  "key_parts": getattr(self, "_parts", None), "inputs_key": getattr(self, "_inputs_key", None),
                  "definition": definition_hash(command), "platform": platform.platform(),
                  "python": platform.python_version(), "executable": exe}
        with self.store.tx() as c:
            run_id = c.execute(
                "INSERT INTO runs(task_id,command_id,key,status,checkpoints,dirty,started,runner_pid,record,"
                "runner_start) VALUES(?,?,?,'RUNNING',?,?,?,?,?,?)",
                (task_id, command_id, key, canonical(checkpoints), int(dirty), started, os.getpid(),
                 canonical(record), process_start(os.getpid()))).lastrowid
        folder = self.runs_dir / f"run-{run_id:06d}"
        folder.mkdir(parents=True, exist_ok=True)
        scratch = folder / "home"
        out, err = folder / "stdout.log", folder / "stderr.log"
        env_extra = {f"HARNESS_REPO_{n.upper().replace('-', '_')}": str(p) for n, p in worktrees.items()}
        env_extra.update(extra_env or {})
        isolate = bool(self.policy.get("isolate_home", False))
        if isolate:
            scratch.mkdir(exist_ok=True)
        env, secrets = environment(command, env_extra, forbidden, scratch, isolate)
        status, code, reason = INFRA, None, ""
        try:
            mode = self.policy.get("network_isolation", "best-effort")
            prefix = netns_prefix() if not command["network"] and mode != "off" else None
            record["network_enforced"] = bool(prefix) if not command["network"] else None
            if command["platforms"] and platform.system().lower() not in command["platforms"]:
                reason = "command is not supported on this operating system"
            elif exe is None:
                reason = f"'{command['argv'][0]}' is not installed or cwd is missing"
            elif exe.lower().endswith((".cmd", ".bat")) and any(
                    ch in a for a in command["argv"][1:] for ch in "&|<>^%\""):
                reason = "batch-file arguments may not contain shell metacharacters"
            elif not command["network"] and mode == "required" and not prefix:
                reason = "network isolation is required by policy but is not available on this machine"
            else:
                flags, safe_env = python_safe_flag(command, exe)
                env.update(safe_env)
                record["safe_path"] = bool(safe_env)
                status, code, reason = self._spawn([*(prefix or []), exe, *flags,
                                                    *command["argv"][1:]], cwd, env,
                                                   command, out, err, secrets, run_id, record)
        except KeyboardInterrupt:
            self._finish(run_id, INTERRUPTED, None, record, out, err, "interrupted by user")
            raise
        except OSError as e:
            reason = str(e)
        return self._finish(run_id, status, code, record, out, err, reason)

    def _spawn(self, argv, cwd, env, command, out, err, secrets, run_id=None, record=None):
        kwargs = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else \
            {"start_new_session": True}
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, **kwargs)
        if run_id is not None and record is not None:  # COR-11: owned process group known before waiting
            record.update(child_pid=proc.pid, child_start=process_start(proc.pid))
            with self.store.tx() as c:
                c.execute("UPDATE runs SET record=? WHERE id=? AND status='RUNNING'", (canonical(record), run_id))
        limit = self.project.limits["log_bytes"]
        pumps = [pump_to(s, p, secrets, limit) for s, p in ((proc.stdout, out), (proc.stderr, err))]
        deadline = time.monotonic() + command["timeout"]
        status = None
        try:
            while proc.poll() is None:
                if time.monotonic() > deadline:
                    status = TIMEOUT
                elif self.store.get_meta("cancel_requested"):
                    status = CANCELLED
                if status:
                    _kill_tree(proc)
                    break
                try:
                    proc.wait(0.2)
                except subprocess.TimeoutExpired:
                    pass
            proc.wait(30)
        except BaseException:
            _kill_tree(proc)
            raise
        if os.name != "nt":  # leftover grandchildren of a finished command are not allowed to linger
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        for t in pumps:
            t.join(10)
        code = proc.returncode
        if status == TIMEOUT:
            return status, None, f"timed out after {command['timeout']}s"
        if status == CANCELLED:
            return status, None, "cancelled"
        if code in command["expect"]:
            return PASSED, code, ""
        if code in command["infra_exit_codes"]:
            return INFRA, code, "exit code classified as infrastructure failure"
        return FAILED, code, f"exit {code}, expected {command['expect']}"

    def _finish(self, run_id, status, code, record, out, err, reason):
        for name, path in (("stdout", out), ("stderr", err)):
            path.touch(exist_ok=True)
            record[name] = {"path": path.relative_to(self.project.dir).as_posix(), "sha256": file_sha(path)}
        record["reason"] = reason
        with self.store.tx() as c:
            row = dict(c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone())
            row.update(status=status, exit_code=code, record=canonical(record))
            digest = run_digest(row)
            c.execute("UPDATE runs SET status=?,exit_code=?,finished=?,record=?,digest=? WHERE id=?",
                      (status, code, iso(), canonical(record), digest, run_id))
            row = dict(c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone())
            self.store.event("run", task_id=row["task_id"], run=run_id, command=row["command_id"], status=status,
                             digest=digest)
        row["record"] = record
        row["reused"] = False
        return row

    def newest_failure(self, command_id, keys, after=0):
        """The newest clean run of `command_id` after run `after` that FAILED or timed out on inputs named by
        any of `keys`. Runs from any checkout count: only a pass needs a clean harness checkout. Runs with no
        verdict on the code (infrastructure error, cancelled, interrupted) and runs on uncommitted changes
        do not count. Deliberately not integrity-filtered: doubt about a failure must not restore a pass."""
        keys = {k for k in keys if k}
        for row in self.store.all("SELECT id,key,status,record FROM runs WHERE command_id=? AND id>? AND dirty=0 "
                                  "AND status IN ('FAILED','TIMEOUT') ORDER BY id DESC", command_id, after):
            if row["key"] in keys or json.loads(row["record"]).get("inputs_key") in keys:
                return row
        return None

    def superseded_by(self, row, inputs_key=None):
        """The newer failure that withdraws the passing run `row`, or None. The run itself stays on record."""
        record = row["record"] if isinstance(row["record"], dict) else json.loads(row["record"])
        return self.newest_failure(row["command_id"], (row["key"], record.get("inputs_key"), inputs_key),
                                   after=row["id"])

    def reusable(self, key, inputs_key=None):
        """The newest clean PASSED run with this key whose logs and digest are still intact and which no newer
        failure on the same inputs has superseded. The planner and the executor both decide through here."""
        for row in self.store.all("SELECT * FROM runs WHERE key=? AND status='PASSED' AND dirty=0 "
                                  "ORDER BY id DESC", key):
            if json.loads(row["record"]).get("checkout") != "verification":
                continue  # NEW-4: only runs in a clean harness checkout of the commit can stand in for a check
            if self.untampered(row) and self.logs_intact(row):
                if self.superseded_by(row, inputs_key):
                    return None  # an even older pass is no better evidence than this one
                row["record"] = json.loads(row["record"])
                return row
        return None

    def untampered(self, row):
        """The row matches the digest computed when it finished, and the event log recorded that digest."""
        if not row.get("digest") or run_digest(row) != row["digest"]:
            return False
        # Event data is canonical JSON (sorted keys, no spaces), so this match is exact without JSON1.
        for ev in self.store.all("SELECT data FROM events WHERE kind='run' AND data LIKE ? ORDER BY seq DESC",
                                 f'%"run":{int(row["id"])},%'):
            data = json.loads(ev["data"])
            if data.get("run") == row["id"]:
                return data.get("digest") == row["digest"]
        return False

    def logs_intact(self, row):
        record = row["record"] if isinstance(row["record"], dict) else json.loads(row["record"])
        for name in ("stdout", "stderr"):
            entry = record.get(name)
            if not entry:
                return False
            path = self.project.dir / entry["path"]
            if not path.is_file() or file_sha(path) != entry["sha256"]:
                return False
        return True

    def excerpt(self, row, lines=20):
        """Compact failure summary for humans and agents; full logs stay on disk."""
        record = row["record"] if isinstance(row["record"], dict) else json.loads(row["record"])
        out = [f"run-{row['id']:06d} {row['command_id']}: {row['status']} "
               f"{record.get('reason', '')}".rstrip()] if row.get("id") else \
            [f"{row.get('command_id')}: {row['status']} {record.get('reason', '')}".rstrip()]
        for name in ("stdout", "stderr"):
            path = self.project.dir / record.get(name, {}).get("path", "missing")
            if path.is_file():
                tail = path.read_text(encoding="utf-8", errors="replace").rstrip().splitlines()[-lines:]
                if tail:
                    out += [f"--- {name} (last {len(tail)} lines; full: {path}) ---", *tail]
        return "\n".join(out)


def reconcile_runs(store):
    """RUNNING records whose runner is gone become INTERRUPTED (never PASSED) -- unless the command's own
    process group is still alive, in which case the run is reported as an orphan and left alone."""
    n, orphans = 0, []
    with store.tx() as c:
        for r in c.execute("SELECT id,runner_pid,runner_start,task_id,record FROM runs WHERE status='RUNNING'"
                           ).fetchall():
            if r["runner_pid"] == os.getpid() or identity_alive(r["runner_pid"], r["runner_start"]):
                continue
            record = json.loads(r["record"])
            if group_alive(record.get("child_pid"), record.get("child_start")):
                orphans.append({"run": r["id"], "task_id": r["task_id"], "pgid": record.get("child_pid")})
                continue
            c.execute("UPDATE runs SET status='INTERRUPTED',finished=? WHERE id=?", (iso(), r["id"]))
            store.event("run_interrupted", task_id=r["task_id"], run=r["id"])
            n += 1
    reconcile_runs.orphans = orphans
    return n


reconcile_runs.orphans = []


def aggregate(results):
    """Fail closed. results: [{command_id, mandatory, status}] where status may be 'MISSING' or 'SKIPPED'."""
    mandatory = [r for r in results if r.get("mandatory", True)]
    if not mandatory:
        return "EMPTY"
    statuses = {r["status"] for r in mandatory}
    if statuses == {PASSED}:
        return "PASSED"
    if statuses & {FAILED}:
        return "FAILED"
    if statuses & {TIMEOUT, INFRA}:
        return "INFRA_ERROR"
    return "INCOMPLETE"


__all__ = ["Executor", "aggregate", "reconcile_runs", "redact", "redact_obj", "git_isolation", "pin_hashes",
           "script_files", "resolve", "netns_prefix", "pid_alive"]
