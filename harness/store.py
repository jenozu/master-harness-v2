from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS projects (
  project_id TEXT PRIMARY KEY, name TEXT NOT NULL, root TEXT NOT NULL,
  config_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
  task_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, phase_id TEXT NOT NULL,
  objective TEXT NOT NULL, execution_type TEXT NOT NULL, state TEXT NOT NULL,
  scope_json TEXT NOT NULL, acceptance_json TEXT NOT NULL, retry_limit INTEGER NOT NULL DEFAULT 0,
  generation INTEGER NOT NULL DEFAULT 0, updated_at TEXT NOT NULL,
  FOREIGN KEY(project_id) REFERENCES projects(project_id)
);
CREATE TABLE IF NOT EXISTS dependencies (
  task_id TEXT NOT NULL, depends_on TEXT NOT NULL, dependency_type TEXT NOT NULL DEFAULT 'completion',
  PRIMARY KEY(task_id, depends_on), FOREIGN KEY(task_id) REFERENCES tasks(task_id), FOREIGN KEY(depends_on) REFERENCES tasks(task_id)
);
CREATE TABLE IF NOT EXISTS claims (
  claim_id TEXT PRIMARY KEY, task_id TEXT NOT NULL, agent_id TEXT NOT NULL, session_id TEXT NOT NULL,
  generation INTEGER NOT NULL, lease_until TEXT NOT NULL, heartbeat_at TEXT NOT NULL,
  repository TEXT NOT NULL, branch TEXT NOT NULL, worktree TEXT NOT NULL, starting_commit TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1, FOREIGN KEY(task_id) REFERENCES tasks(task_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS active_task_claim ON claims(task_id) WHERE active = 1;
CREATE TABLE IF NOT EXISTS events (
  event_id TEXT PRIMARY KEY, event_type TEXT NOT NULL, entity_id TEXT NOT NULL,
  payload_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS commands (
  command_id TEXT PRIMARY KEY, definition_json TEXT NOT NULL, definition_hash TEXT NOT NULL, approved INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS evidence (
  evidence_id TEXT PRIMARY KEY, command_id TEXT NOT NULL, input_fingerprint TEXT NOT NULL,
  result_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS approvals (
  approval_id TEXT PRIMARY KEY, operation TEXT NOT NULL, scope TEXT NOT NULL, target TEXT NOT NULL,
  checkpoint TEXT NOT NULL, reason TEXT NOT NULL, restrictions TEXT NOT NULL, expires_at TEXT, approver TEXT, status TEXT NOT NULL
);
"""


class StateStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._transaction_lock = threading.RLock()
        self.conn = sqlite3.connect(self.path, timeout=30, isolation_level=None, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA busy_timeout=30000")
        self.conn.executescript(SCHEMA)
        if self.conn.execute("SELECT COUNT(*) FROM schema_version").fetchone()[0] == 0:
            self.conn.execute("INSERT INTO schema_version VALUES (1)")

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._transaction_lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield self.conn
                self.conn.execute("COMMIT")
            except Exception:
                self.conn.execute("ROLLBACK")
                raise

    def event(self, event_type: str, entity_id: str, payload: dict[str, Any]) -> None:
        self.conn.execute("INSERT INTO events VALUES (?, ?, ?, ?, ?)", (str(uuid.uuid4()), event_type, entity_id, json.dumps(payload), utcnow()))

    def create_project(self, project_id: str, name: str, root: str, config: dict[str, Any]) -> None:
        with self.transaction():
            self.conn.execute("INSERT INTO projects VALUES (?, ?, ?, ?, ?)", (project_id, name, root, json.dumps(config), utcnow()))
            self.event("project.created", project_id, {"name": name, "root": root})

    def add_task(self, task_id: str, project_id: str, phase_id: str, objective: str, execution_type: str,
                 scope: list[str] | None = None, acceptance: list[str] | None = None, state: str = "PLANNED",
                 retry_limit: int = 0) -> None:
        with self.transaction():
            self.conn.execute("INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)",
                (task_id, project_id, phase_id, objective, execution_type, state, json.dumps(scope or []), json.dumps(acceptance or []), retry_limit, utcnow()))
            self.event("task.created", task_id, {"state": state})

    def add_dependency(self, task_id: str, depends_on: str, dependency_type: str = "completion") -> None:
        with self.transaction():
            self.conn.execute("INSERT INTO dependencies VALUES (?, ?, ?)", (task_id, depends_on, dependency_type))
            self.event("dependency.created", task_id, {"depends_on": depends_on, "type": dependency_type})

    def get_task(self, task_id: str) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()

    def list_tasks(self) -> list[sqlite3.Row]:
        return list(self.conn.execute("SELECT * FROM tasks ORDER BY task_id"))

    def dependencies_satisfied(self, task_id: str) -> bool:
        row = self.conn.execute("""SELECT COUNT(*) FROM dependencies d JOIN tasks t ON t.task_id=d.depends_on
            WHERE d.task_id=? AND t.state NOT IN ('VERIFIED','ACCEPTED','COMPLETED')""", (task_id,)).fetchone()
        return row[0] == 0

    def set_state(self, task_id: str, state: str) -> None:
        with self.transaction():
            self.conn.execute("UPDATE tasks SET state=?, updated_at=? WHERE task_id=?", (state, utcnow(), task_id))
            self.event("task.state_changed", task_id, {"state": state})

    def claim(self, task_id: str, agent_id: str, session_id: str, repository: str, branch: str, worktree: str,
              starting_commit: str, lease_seconds: int = 900) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        lease = (now + timedelta(seconds=lease_seconds)).isoformat()
        with self.transaction():
            task = self.conn.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
            if not task or task["state"] not in ("READY", "PLANNED") or not self.dependencies_satisfied(task_id):
                raise RuntimeError(f"task is not claimable: {task_id}")
            generation = task["generation"] + 1
            claim_id = str(uuid.uuid4())
            self.conn.execute("INSERT INTO claims VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
                (claim_id, task_id, agent_id, session_id, generation, lease, now.isoformat(), repository, branch, worktree, starting_commit))
            self.conn.execute("UPDATE tasks SET state='CLAIMED', generation=?, updated_at=? WHERE task_id=?", (generation, now.isoformat(), task_id))
            self.event("task.claimed", task_id, {"claim_id": claim_id, "agent_id": agent_id, "generation": generation})
            return {"claim_id": claim_id, "generation": generation, "lease_until": lease}

    def renew(self, claim_id: str, generation: int, lease_seconds: int = 900) -> None:
        lease = (datetime.now(timezone.utc) + timedelta(seconds=lease_seconds)).isoformat()
        with self.transaction():
            updated = self.conn.execute("UPDATE claims SET lease_until=?, heartbeat_at=? WHERE claim_id=? AND generation=? AND active=1", (lease, utcnow(), claim_id, generation)).rowcount
            if updated != 1:
                raise RuntimeError("stale or unknown claim")

    def release(self, claim_id: str, generation: int, state: str = "READY") -> None:
        with self.transaction():
            row = self.conn.execute("SELECT task_id FROM claims WHERE claim_id=? AND generation=? AND active=1", (claim_id, generation)).fetchone()
            if not row:
                raise RuntimeError("stale or unknown claim")
            self.conn.execute("UPDATE claims SET active=0 WHERE claim_id=?", (claim_id,))
            self.conn.execute("UPDATE tasks SET state=?, updated_at=? WHERE task_id=? AND generation=?", (state, utcnow(), row["task_id"], generation))
            self.event("task.released", row["task_id"], {"claim_id": claim_id, "state": state})

    def recover_expired(self) -> int:
        now = utcnow()
        with self.transaction():
            rows = self.conn.execute("SELECT claim_id, task_id, generation FROM claims WHERE active=1 AND lease_until < ?", (now,)).fetchall()
            for row in rows:
                self.conn.execute("UPDATE claims SET active=0 WHERE claim_id=?", (row["claim_id"],))
                self.conn.execute("UPDATE tasks SET state='INTERRUPTED', updated_at=? WHERE task_id=? AND generation=?", (now, row["task_id"], row["generation"]))
                self.event("claim.expired", row["task_id"], {"claim_id": row["claim_id"]})
            return len(rows)

    def snapshot(self) -> dict[str, Any]:
        return {"projects": [dict(x) for x in self.conn.execute("SELECT * FROM projects")], "tasks": [dict(x) for x in self.list_tasks()], "events": [dict(x) for x in self.conn.execute("SELECT * FROM events ORDER BY created_at")]} 
