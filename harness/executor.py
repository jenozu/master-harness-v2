"""Layer D: run approved commands without a shell and record immutable evidence."""
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import threading
import time

from . import gitops
from .util import Refused, canonical, file_sha, inside, iso, path_match, pid_alive, sha

BASE_ENV = ("PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "TEMP", "TMP", "TMPDIR",
            "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "LANG", "LC_ALL",
            "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE")
LOCKFILES = ("requirements*.txt", "poetry.lock", "uv.lock", "Pipfile.lock", "package-lock.json",
             "pnpm-lock.yaml", "yarn.lock", "pyproject.toml", "package.json", "Cargo.lock", "go.sum")
SECRET_PATTERNS = re.compile(
    r"(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}"
    r"|xox[abprs]-[A-Za-z0-9-]{10,}|(?i:bearer )[A-Za-z0-9._~+/-]{16,}=*"
    r"|(?i:(?:password|passwd|secret|token|api[_-]?key)\s*[=:]\s*)[^\s'\"]{6,})")
PASSED, FAILED, TIMEOUT, CANCELLED, INTERRUPTED, INFRA = (
    "PASSED", "FAILED", "TIMEOUT", "CANCELLED", "INTERRUPTED", "INFRA_ERROR")


def redact(text, secrets):
    for s in secrets:
        text = text.replace(s, "[REDACTED]")
    return SECRET_PATTERNS.sub("[REDACTED]", text)


def environment(command, extra):
    env = {k: v for k, v in os.environ.items() if k.upper() in BASE_ENV}
    secrets = []
    for name in command["env_passthrough"]:
        if name in os.environ:
            env[name] = os.environ[name]
            if len(os.environ[name]) >= 4:
                secrets.append(os.environ[name])
    env.update({k: str(v) for k, v in command["env"].items()})
    env.update(extra or {})
    env.setdefault("CI", "1")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env, secrets


def resolve(command, cwd):
    """argv[0] -> absolute executable, or None when it is not installed."""
    first = command["argv"][0]
    if first in ("{python}", "python", "python3"):
        return sys.executable
    if "/" in first or "\\" in first:
        p = inside(cwd, first)
        return str(p) if p.is_file() else None
    return shutil.which(first)


def definition_hash(command):
    return sha(command)


def evidence_key(project, command_id, checkpoints, worktrees, exact):
    """Everything a result depends on. Equal keys mean an earlier pass is still applicable.

    With `exact` (final acceptance) or no declared inputs, the whole commit tree counts;
    otherwise only the files matching `inputs` plus dependency lockfiles.
    """
    command = project.commands[command_id]
    content = {}
    for repo, commit in checkpoints.items():
        cwd = worktrees[repo]
        if exact:
            content[repo] = commit
        elif not command["inputs"]:
            content[repo] = gitops.tree(cwd, commit)
        else:
            files = gitops.tracked(cwd, commit)
            content[repo] = {p: b for p, b in files.items()
                             if any(path_match(p, g) for g in command["inputs"])
                             or any(path_match(p.rsplit("/", 1)[-1], g) for g in LOCKFILES)}
    passthrough = {n: sha(os.environ.get(n, "")) for n in command["env_passthrough"]}
    return sha({"command": command_id, "definition": definition_hash(command), "content": content,
                "platform": [platform.system(), platform.machine()], "python": platform.python_version(),
                "env": passthrough})


def _kill_tree(proc):
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        proc.kill()
    except OSError:
        pass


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


class Executor:
    def __init__(self, project, store):
        self.project, self.store = project, store
        self.runs_dir = project.dir / "runs"

    def run(self, command_id, worktrees, task_id=None, exact=False, reuse=True, extra_env=None):
        """Run one manifest command. `worktrees` maps repository name -> checkout; the first is primary."""
        if command_id not in self.project.commands:
            raise Refused(f"command '{command_id}' is not in the approved manifest")
        command = self.project.commands[command_id]
        repo = command["repository"] or next(iter(worktrees))
        if repo not in worktrees:
            raise Refused(f"command '{command_id}' needs repository '{repo}', which this task does not check out")
        primary = worktrees[repo]
        cwd = inside(primary, command["cwd"])
        for rel in command["pinned_files"]:
            here, control = inside(primary, rel), inside(self.project.repo_path(repo), rel)
            if not here.is_file() or not control.is_file() or \
                    here.read_bytes().replace(b"\r\n", b"\n") != control.read_bytes().replace(b"\r\n", b"\n"):
                raise Refused(f"pinned script '{rel}' differs from the trusted copy; command not run")
        checkpoints = {repo: gitops.rev(path) for repo, path in worktrees.items()}
        dirty = any(gitops.dirty_files(path) for path in worktrees.values())
        key = evidence_key(self.project, command_id, checkpoints, worktrees, exact)
        if reuse and not dirty and not command["modifies_files"]:
            prior = self.reusable(key)
            if prior:
                self.store.event("evidence_reused", task_id=task_id, run=prior["id"], command=command_id,
                                 checkpoints=checkpoints)
                return {**prior, "reused": True, "applied_to": checkpoints}
        attempts = 0
        while True:
            attempts += 1
            result = self._once(command_id, command, cwd, worktrees, checkpoints, dirty, key, task_id,
                                attempts, extra_env)
            retryable = result["status"] in (TIMEOUT, INFRA) and attempts <= command["retries"]
            if not retryable:
                return result

    def _once(self, command_id, command, cwd, worktrees, checkpoints, dirty, key, task_id, attempt, extra_env):
        started = iso()
        record = {"argv": command["argv"], "cwd": command["cwd"], "attempt": attempt,
                  "definition": definition_hash(command), "platform": platform.platform(),
                  "python": platform.python_version()}
        with self.store.tx() as c:
            run_id = c.execute(
                "INSERT INTO runs(task_id,command_id,key,status,checkpoints,dirty,started,runner_pid,record)"
                " VALUES(?,?,?,'RUNNING',?,?,?,?,?)",
                (task_id, command_id, key, canonical(checkpoints), int(dirty), started, os.getpid(),
                 canonical(record))).lastrowid
        folder = self.runs_dir / f"run-{run_id:06d}"
        folder.mkdir(parents=True, exist_ok=True)
        out, err = folder / "stdout.log", folder / "stderr.log"
        env_extra = {f"HARNESS_REPO_{n.upper().replace('-', '_')}": str(p) for n, p in worktrees.items()}
        env_extra.update(extra_env or {})
        env, secrets = environment(command, env_extra)
        status, code, reason = INFRA, None, ""
        try:
            exe = resolve(command, cwd) if cwd.is_dir() else None
            if command["platforms"] and platform.system().lower() not in command["platforms"]:
                reason = "command is not supported on this operating system"
            elif exe is None:
                reason = f"'{command['argv'][0]}' is not installed or cwd is missing"
            elif exe.lower().endswith((".cmd", ".bat")) and any(
                    ch in a for a in command["argv"][1:] for ch in "&|<>^%\""):
                reason = "batch-file arguments may not contain shell metacharacters"
            else:
                status, code, reason = self._spawn([exe, *command["argv"][1:]], cwd, env, command, out, err,
                                                   secrets)
        except KeyboardInterrupt:
            self._finish(run_id, INTERRUPTED, None, record, out, err, "interrupted by user")
            raise
        except OSError as e:
            reason = str(e)
        return self._finish(run_id, status, code, record, out, err, reason)

    def _spawn(self, argv, cwd, env, command, out, err, secrets):
        kwargs = {} if os.name == "nt" else {"start_new_session": True}
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, **kwargs)
        limit = self.project.limits["log_bytes"]
        pumps = [threading.Thread(target=_pump, args=(s, p, secrets, limit), daemon=True)
                 for s, p in ((proc.stdout, out), (proc.stderr, err))]
        for t in pumps:
            t.start()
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
            c.execute("UPDATE runs SET status=?,exit_code=?,finished=?,record=? WHERE id=?",
                      (status, code, iso(), canonical(record), run_id))
            row = dict(c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone())
            self.store.event("run", task_id=row["task_id"], run=run_id, command=row["command_id"], status=status)
        row["record"] = record
        row["reused"] = False
        return row

    def reusable(self, key):
        """The newest clean PASSED run with this key whose logs are still intact."""
        for row in self.store.all("SELECT * FROM runs WHERE key=? AND status='PASSED' AND dirty=0 "
                                  "ORDER BY id DESC", key):
            row["record"] = json.loads(row["record"])
            if self.logs_intact(row):
                return row
        return None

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
        out = [f"run-{row['id']:06d} {row['command_id']}: {row['status']} "
               f"{row['record'].get('reason', '')}".rstrip()]
        for name in ("stdout", "stderr"):
            path = self.project.dir / row["record"].get(name, {}).get("path", "missing")
            if path.is_file():
                tail = path.read_text(encoding="utf-8", errors="replace").rstrip().splitlines()[-lines:]
                if tail:
                    out += [f"--- {name} (last {len(tail)} lines; full: {path}) ---", *tail]
        return "\n".join(out)


def reconcile_runs(store):
    """Mark RUNNING records whose runner process is gone as INTERRUPTED (never as passed)."""
    n = 0
    with store.tx() as c:
        for r in c.execute("SELECT id,runner_pid,task_id FROM runs WHERE status='RUNNING'").fetchall():
            if r["runner_pid"] == os.getpid() or pid_alive(r["runner_pid"]):
                continue
            c.execute("UPDATE runs SET status='INTERRUPTED',finished=? WHERE id=?", (iso(), r["id"]))
            store.event("run_interrupted", task_id=r["task_id"], run=r["id"])
            n += 1
    return n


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
