"""Layer E: provider-independent agent adapters.

level: "automated"  the harness starts and observes the session (mock, process)
       "manual"     a person opens a session and gives it the packet
"""
import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path

from . import gitops
from .executor import BASE_ENV, _kill_tree, git_isolation, known_secrets, pump_to
from .util import ConfigError, inside, write_json

USAGE_LIMIT = r"(?i)usage limit|rate limit|quota exceeded|limit reached|too many requests"


class Adapter:
    level = "manual"

    def __init__(self, name, config=None):
        self.name, self.config = name, config or {}

    def capabilities(self):
        return self.config.get("capabilities")  # None means unrestricted

    def supports(self, spec):
        have = self.capabilities()
        return have is None or set(spec["capabilities"]) <= set(have)

    def available(self):
        return True

    def submit(self, harness, claim, packet) -> dict:
        """Start (or queue) an assignment. Returns {"session_id":…, "pid":…}."""
        return {"session_id": claim["session_id"], "pid": None}

    def status(self, session_id):
        """'running', 'exited' or 'unknown'."""
        return "unknown"

    def cancel(self, session_id):
        return False

    def wait_stopped(self, session_id, timeout=15):
        """True once the session is known to have ended (default: whatever status reports)."""
        return self.status(session_id) != "running"

    def retrieve_handoff(self, harness, claim):
        """Move a handoff the agent wrote in its worktree into the control inbox."""
        outbox = Path(claim["worktree"]) / ".harness" / "outbox.json"
        if outbox.is_file() and not outbox.is_symlink():
            target = harness.project.dir / "inbox" / f"{claim['task_id']}.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(outbox), str(target))

    def classify_error(self, session_id):
        """'usage_limit' or 'error' for a session that ended without a handoff."""
        return "error"


class ManualAdapter(Adapter):
    pass


class MockAdapter(Adapter):
    """Deterministic stand-in for tests and demos.

    script[task_id] is a list with one step per assignment (the last repeats). A step is
    {"writes": {path: text}, "outcome": "ok"|"usage_limit"|"crash"|"silent", "verdict": "approve"}.
    """
    level = "automated"

    def __init__(self, name="mock", config=None, script=None):
        super().__init__(name, config)
        self.script = script if script is not None else (config or {}).get("script", {})
        self.count, self.results, self.calls = {}, {}, []

    def submit(self, harness, claim, packet):
        tid = claim["task_id"]
        key = (tid, claim["role"])
        number = self.count.get(key, 0)
        self.count[key] = number + 1
        steps = self.script.get(f"{tid}:review" if claim["role"] == "reviewer" else tid) or [{}]
        step = steps[min(number, len(steps) - 1)]
        session = uuid.uuid4().hex
        self.calls.append((tid, claim["role"], claim["agent_id"]))
        outcome = step.get("outcome", "ok")
        self.results[session] = outcome
        work = Path(claim["worktree"])
        spec = harness.task(tid)["spec"]
        reviewing = claim["role"] == "reviewer" or spec["type"] == "REVIEW"
        writes = step.get("writes")
        if writes is None and not reviewing:
            writes = {f.replace("**", "mock").replace("*", "mock"): f"{tid} attempt {number + 1}\n"
                      for f in spec["files"][:1]}
        for rel, text in (writes or {}).items():
            target = inside(work, rel)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
        if outcome == "ok":
            if writes:
                gitops.git(work, "add", "--", *writes)
                gitops.git(work, *gitops.IDENTITY, "commit", "-q", "--allow-empty", "-m", f"mock: {tid}")
            body = harness.template(tid)
            if reviewing:
                body.update(verdict=step.get("verdict", "approve"), findings=step.get("findings", []))
            write_json(work / ".harness" / "outbox.json", body)
        return {"session_id": session, "pid": None}

    def status(self, session_id):
        return "exited" if session_id in self.results else "unknown"

    def classify_error(self, session_id):
        return "usage_limit" if self.results.get(session_id) == "usage_limit" else "error"


class ProcessAdapter(Adapter):
    """Run a coding-agent CLI in its headless mode. The argv comes from trusted project.json.

    The packet is sent on stdin; "{packet}" and "{worktree}" in argv are substituted.
    """
    level = "automated"

    def __init__(self, name, config):
        super().__init__(name, config)
        if not config.get("argv"):
            raise ConfigError(f"adapter {name}: a process adapter needs argv")
        self.sessions = {}

    def available(self):
        return shutil.which(self.config["argv"][0]) is not None

    def submit(self, harness, claim, packet):
        session = uuid.uuid4().hex
        log = harness.project.dir / "runs" / f"agent-{claim['task_id']}-g{claim['generation']}.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        keep = set(BASE_ENV) | {n.upper() for n in self.config.get("env_passthrough", [])}
        env = {k: v for k, v in os.environ.items() if k.upper() in keep}
        passed = [os.environ[n] for n in self.config.get("env_passthrough", []) if n in os.environ]
        if self.config.get("git_isolation", True):
            # Cooperative for agents (an agent controls its own subprocesses), but it stops accidental pushes
            # and credential-helper use by default. Server-side branch protection is the real enforcement.
            env.update(git_isolation())
        env["HARNESS_AGENT_ID"] = claim["agent_id"]
        env["HARNESS_SESSION_ID"] = claim["session_id"]
        env["HARNESS_ASSIGNMENT_GENERATION"] = str(claim["generation"])
        argv = [a.replace("{packet}", str(packet)).replace("{worktree}", claim["worktree"])
                for a in self.config["argv"]]
        argv[0] = shutil.which(argv[0]) or argv[0]
        with open(packet, "rb") as stdin:
            proc = subprocess.Popen(argv, cwd=claim["worktree"], env=env, stdin=stdin, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT,
                                    **({} if os.name == "nt" else {"start_new_session": True}))
        # SEC-05: agent output reaches disk only through the redacting writer.
        pump = pump_to(proc.stdout, log, known_secrets(passed), harness.project.limits["log_bytes"])
        self.sessions[session] = (proc, log, pump)
        return {"session_id": session, "pid": proc.pid}

    def status(self, session_id):
        if session_id not in self.sessions:
            return "unknown"
        proc, _, pump = self.sessions[session_id]
        if proc.poll() is None:
            return "running"
        pump.join(5)
        return "exited"

    def cancel(self, session_id):
        if self.status(session_id) != "running":
            return False
        _kill_tree(self.sessions[session_id][0])
        return True

    def wait_stopped(self, session_id, timeout=15):
        """Reap the process; True only when it has exited (POSIX: its whole process group was signalled;
        Windows: taskkill /T, descendants best effort)."""
        proc, _, pump = self.sessions[session_id]
        try:
            proc.wait(timeout)
        except subprocess.TimeoutExpired:
            return False
        pump.join(5)
        return proc.poll() is not None

    def classify_error(self, session_id):
        proc, log, pump = self.sessions[session_id]
        pump.join(5)
        tail = log.read_bytes()[-4000:].decode("utf-8", "replace") if log.is_file() else ""
        pattern = self.config.get("usage_limit_pattern", USAGE_LIMIT)
        return "usage_limit" if proc.returncode != 0 and re.search(pattern, tail) else "error"


KINDS = {"manual": ManualAdapter, "mock": MockAdapter, "process": ProcessAdapter}

# Starting points for project.json "adapters". Nothing here runs unless the owner copies a preset into the
# trusted configuration; real providers are never activated by the harness itself. The argv follows each
# CLI's documented headless mode at the time of writing; verify it against your installed version.
PRESETS = {
    "claude-code": {"type": "process", "argv": ["claude", "-p", "--output-format", "text"],
                    "usage_limit_pattern": r"(?i)usage limit|rate limit|limit reached|5-hour limit|quota",
                    "timeout_seconds": 3600, "cooldown_seconds": 3600},
    "codex": {"type": "process", "argv": ["codex", "exec", "-"],
              "usage_limit_pattern": r"(?i)usage limit|rate limit|quota exceeded|too many requests",
              "timeout_seconds": 3600, "cooldown_seconds": 3600},
}


def load(project):
    """Adapters from project.json; a manual adapter always exists as the fallback."""
    out = {}
    for name, cfg in project.adapters.items():
        kind = KINDS.get(cfg.get("type"))
        if not kind:
            raise ConfigError(f"adapter {name}: unknown type {cfg.get('type')!r}")
        out[name] = kind(name, cfg)
    out.setdefault("manual", ManualAdapter("manual"))
    return out


def describe(adapters):
    return [{"name": a.name, "level": a.level, "available": a.available(),
             "capabilities": a.capabilities()} for a in adapters.values()]

