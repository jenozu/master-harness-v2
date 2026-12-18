from __future__ import annotations

import hashlib
import json
import os
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from .models import CommandSpec, ExecutionResult
from .store import StateStore


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class CommandRegistry:
    def __init__(self, store: StateStore):
        self.store = store

    def register(self, spec: CommandSpec, approved: bool = False) -> None:
        payload = json.dumps(spec.__dict__, sort_keys=True)
        self.store.conn.execute("INSERT OR REPLACE INTO commands VALUES (?, ?, ?, ?)", (spec.command_id, payload, _hash(payload), int(approved)))

    def get(self, command_id: str) -> tuple[CommandSpec, bool]:
        row = self.store.conn.execute("SELECT * FROM commands WHERE command_id=?", (command_id,)).fetchone()
        if not row:
            raise KeyError(command_id)
        data = json.loads(row["definition_json"])
        return CommandSpec(**{k: tuple(v) if k in ("argv", "expected_exit_codes") else v for k, v in data.items()}), bool(row["approved"])


class LocalExecutor:
    def __init__(self, store: StateStore, evidence_dir: str | Path):
        self.store = store
        self.evidence_dir = Path(evidence_dir)
        self.evidence_dir.mkdir(parents=True, exist_ok=True)

    def run(self, command_id: str, input_fingerprint: str = "", env_allowlist: Iterable[str] = ()) -> ExecutionResult:
        spec, approved = CommandRegistry(self.store).get(command_id)
        if not approved:
            raise PermissionError(f"command is not approved: {command_id}")
        cwd = Path(spec.cwd).resolve()
        if not cwd.exists():
            raise FileNotFoundError(cwd)
        run_id = str(uuid.uuid4())
        out = self.evidence_dir / f"{run_id}.stdout.log"
        err = self.evidence_dir / f"{run_id}.stderr.log"
        started = _now()
        safe_env = {k: os.environ[k] for k in env_allowlist if k in os.environ}
        safe_env.update({"PYTHONUNBUFFERED": "1"})
        attempts = 0
        status = "FAILED"
        exit_code: int | None = None
        error_class: str | None = None
        summary = ""
        while attempts <= spec.retry_limit:
            attempts += 1
            try:
                completed = subprocess.run(list(spec.argv), cwd=cwd, env=safe_env, capture_output=True, text=True, timeout=spec.timeout_seconds, shell=False)
                exit_code = completed.returncode
                out.write_text(completed.stdout, encoding="utf-8")
                err.write_text(completed.stderr, encoding="utf-8")
                if exit_code in spec.expected_exit_codes:
                    status, summary = "PASSED", "command completed with an expected exit code"
                else:
                    status, error_class, summary = "FAILED", "application", "command returned an unexpected exit code"
                break
            except subprocess.TimeoutExpired as exc:
                out.write_text((exc.stdout or "") if isinstance(exc.stdout, str) else "", encoding="utf-8")
                err.write_text((exc.stderr or "") if isinstance(exc.stderr, str) else "", encoding="utf-8")
                status, error_class, summary = "INTERRUPTED", "timeout", "command exceeded its timeout"
                break
            except OSError as exc:
                out.write_text("", encoding="utf-8")
                err.write_text(str(exc), encoding="utf-8")
                status, error_class, summary = "FAILED", "infrastructure", str(exc)
                break
        completed_at = _now()
        evidence_hash = _hash(json.dumps({"command": command_id, "fingerprint": input_fingerprint, "stdout": out.read_text(encoding="utf-8"), "stderr": err.read_text(encoding="utf-8"), "status": status}, sort_keys=True))
        result = ExecutionResult(run_id, command_id, status, exit_code, started, completed_at, str(out), str(err), evidence_hash, error_class=error_class, summary=summary)
        self.store.conn.execute("INSERT INTO evidence VALUES (?, ?, ?, ?, ?)", (run_id, command_id, input_fingerprint, json.dumps(result.__dict__), completed_at))
        self.store.event("execution.completed", run_id, result.__dict__)
        return result
