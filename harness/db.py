"""Transactional state store: SQLite (WAL), forward-only migrations, hash-chained event log."""
import json
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

from .util import HarnessError, canonical, iso, sha

MIGRATIONS = [
    """
    CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE tasks(
        id TEXT PRIMARY KEY, phase TEXT NOT NULL, spec TEXT NOT NULL, spec_hash TEXT NOT NULL,
        state TEXT NOT NULL, generation INTEGER NOT NULL DEFAULT 0, attempts INTEGER NOT NULL DEFAULT 0,
        branch TEXT, worktree TEXT, base_sha TEXT, head_sha TEXT, author TEXT,
        checks_passed INTEGER NOT NULL DEFAULT 0, note TEXT NOT NULL DEFAULT '', updated TEXT NOT NULL);
    CREATE TABLE claims(
        id INTEGER PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id), agent_id TEXT NOT NULL,
        session_id TEXT NOT NULL, generation INTEGER NOT NULL, role TEXT NOT NULL, status TEXT NOT NULL,
        claimed_at TEXT NOT NULL, expires_at TEXT NOT NULL, heartbeat_at TEXT NOT NULL,
        repository TEXT, branch TEXT, worktree TEXT, base_sha TEXT, pid INTEGER, adapter TEXT);
    CREATE UNIQUE INDEX one_live_claim ON claims(task_id) WHERE status IN ('active','stale');
    CREATE TABLE locks(
        claim_id INTEGER NOT NULL REFERENCES claims(id), repository TEXT NOT NULL,
        kind TEXT NOT NULL, name TEXT NOT NULL);
    CREATE TABLE runs(
        id INTEGER PRIMARY KEY, task_id TEXT, command_id TEXT NOT NULL, key TEXT NOT NULL,
        status TEXT NOT NULL, checkpoints TEXT NOT NULL, dirty INTEGER NOT NULL, exit_code INTEGER,
        started TEXT NOT NULL, finished TEXT, runner_pid INTEGER, record TEXT NOT NULL);
    CREATE INDEX runs_key ON runs(key, status);
    CREATE TRIGGER runs_no_delete BEFORE DELETE ON runs
        BEGIN SELECT RAISE(ABORT,'execution records are immutable'); END;
    CREATE TRIGGER runs_no_rewrite BEFORE UPDATE ON runs WHEN OLD.status <> 'RUNNING'
        BEGIN SELECT RAISE(ABORT,'execution records are immutable'); END;
    CREATE TABLE handoffs(
        id INTEGER PRIMARY KEY, task_id TEXT NOT NULL, generation INTEGER NOT NULL,
        agent_id TEXT NOT NULL, accepted INTEGER NOT NULL, reason TEXT NOT NULL,
        body TEXT NOT NULL, created TEXT NOT NULL);
    CREATE TABLE approvals(
        id INTEGER PRIMARY KEY, task_id TEXT, operation TEXT NOT NULL, scope TEXT NOT NULL,
        target TEXT NOT NULL, checkpoint TEXT NOT NULL, reason TEXT NOT NULL,
        restrictions TEXT NOT NULL DEFAULT '', expires_at TEXT, status TEXT NOT NULL,
        approver TEXT, requested TEXT NOT NULL, decided TEXT);
    CREATE TABLE events(
        seq INTEGER PRIMARY KEY, at TEXT NOT NULL, actor TEXT NOT NULL, kind TEXT NOT NULL,
        task_id TEXT, data TEXT NOT NULL, prev TEXT NOT NULL, hash TEXT NOT NULL);
    CREATE TRIGGER events_no_update BEFORE UPDATE ON events
        BEGIN SELECT RAISE(ABORT,'event history is append-only'); END;
    CREATE TRIGGER events_no_delete BEFORE DELETE ON events
        BEGIN SELECT RAISE(ABORT,'event history is append-only'); END;
    """,
]


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._migrate()

    @property
    def conn(self) -> sqlite3.Connection:
        c = getattr(self._local, "conn", None)
        if c is None:
            c = sqlite3.connect(self.path, timeout=30, isolation_level=None)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA busy_timeout=30000")
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA synchronous=FULL")
            c.execute("PRAGMA foreign_keys=ON")
            self._local.conn = c
        return c

    def close(self):
        c = getattr(self._local, "conn", None)
        if c is not None:
            c.close()
            self._local.conn = None

    @contextmanager
    def tx(self):
        """A write transaction. BEGIN IMMEDIATE makes check-then-write atomic across processes."""
        c = self.conn
        if c.in_transaction:
            yield c
            return
        c.execute("BEGIN IMMEDIATE")
        try:
            yield c
        except BaseException:
            c.execute("ROLLBACK")
            raise
        c.execute("COMMIT")

    def all(self, sql, *args):
        return [dict(r) for r in self.conn.execute(sql, args).fetchall()]

    def one(self, sql, *args):
        r = self.conn.execute(sql, args).fetchone()
        return dict(r) if r else None

    def _migrate(self):
        c = self.conn
        if c.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS):
            return
        with self.tx():
            version = c.execute("PRAGMA user_version").fetchone()[0]
            if version > len(MIGRATIONS):
                raise HarnessError(f"state database is schema v{version}, newer than this harness")
            for number in range(version, len(MIGRATIONS)):
                for statement in _statements(MIGRATIONS[number]):
                    c.execute(statement)
                c.execute(f"PRAGMA user_version={number + 1}")

    def event(self, kind, actor="orchestrator", task_id=None, **data):
        with self.tx() as c:
            last = c.execute("SELECT hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
            prev = last[0] if last else ""
            at, body = iso(), canonical(data)
            digest = sha([prev, at, actor, kind, task_id, body])
            c.execute("INSERT INTO events(at,actor,kind,task_id,data,prev,hash) VALUES(?,?,?,?,?,?,?)",
                      (at, actor, kind, task_id, body, prev, digest))

    def events(self, task_id=None, limit=50):
        where, args = ("WHERE task_id=?", (task_id,)) if task_id else ("", ())
        rows = self.all(f"SELECT * FROM events {where} ORDER BY seq DESC LIMIT ?", *args, limit)
        for r in rows:
            r["data"] = json.loads(r["data"])
        return rows[::-1]

    def get_meta(self, key, default=None):
        r = self.one("SELECT value FROM meta WHERE key=?", key)
        return json.loads(r["value"]) if r else default

    def set_meta(self, key, value):
        with self.tx() as c:
            c.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                      (key, canonical(value)))

    def integrity(self):
        """Return a list of problems (empty when the database and event chain are sound)."""
        problems = [r[0] for r in self.conn.execute("PRAGMA integrity_check") if r[0] != "ok"]
        prev = ""
        for r in self.conn.execute("SELECT * FROM events ORDER BY seq"):
            if r["prev"] != prev or r["hash"] != sha([prev, r["at"], r["actor"], r["kind"], r["task_id"], r["data"]]):
                problems.append(f"event chain broken at seq {r['seq']}")
                break
            prev = r["hash"]
        return problems

    def backup(self, destination):
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        target = sqlite3.connect(destination)
        try:
            self.conn.backup(target)
        finally:
            target.close()
        return destination


def _statements(script):
    buf = ""
    for line in script.splitlines(True):
        buf += line
        if sqlite3.complete_statement(buf):
            yield buf.strip()
            buf = ""
