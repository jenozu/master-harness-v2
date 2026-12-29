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
    # v2 (remediation MH2-R01): normalized project snapshot (adopted from Candidate B's relational design),
    # process identities, signed approvals, immutable verification and release-gate records, quarantine.
    """
    CREATE TABLE projects(
        id TEXT PRIMARY KEY, trust_hash TEXT NOT NULL, owner_fingerprint TEXT NOT NULL DEFAULT '',
        manifest_hash TEXT NOT NULL, updated TEXT NOT NULL);
    CREATE TABLE repositories(
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, name TEXT NOT NULL,
        path TEXT NOT NULL, baseline TEXT NOT NULL, PRIMARY KEY(project_id, name));
    CREATE TABLE phases(
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, id TEXT NOT NULL,
        name TEXT NOT NULL, PRIMARY KEY(project_id, id));
    CREATE TABLE phase_dependencies(
        project_id TEXT NOT NULL, phase_id TEXT NOT NULL, depends_on TEXT NOT NULL,
        PRIMARY KEY(project_id, phase_id, depends_on),
        FOREIGN KEY(project_id, phase_id) REFERENCES phases(project_id, id) ON DELETE CASCADE,
        FOREIGN KEY(project_id, depends_on) REFERENCES phases(project_id, id) ON DELETE CASCADE);
    CREATE TABLE task_dependencies(
        task_id TEXT NOT NULL REFERENCES tasks(id), depends_on TEXT NOT NULL REFERENCES tasks(id),
        kind TEXT NOT NULL CHECK(kind IN ('implemented','verified','accepted')),
        PRIMARY KEY(task_id, depends_on));
    ALTER TABLE claims ADD COLUMN pid_start TEXT;
    ALTER TABLE runs ADD COLUMN runner_start TEXT;
    ALTER TABLE runs ADD COLUMN digest TEXT;
    ALTER TABLE approvals ADD COLUMN payload TEXT;
    ALTER TABLE approvals ADD COLUMN signature TEXT;
    ALTER TABLE approvals ADD COLUMN requested_by TEXT NOT NULL DEFAULT 'orchestrator';
    CREATE TABLE verifications(
        id INTEGER PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id), head_sha TEXT NOT NULL,
        checkpoints TEXT NOT NULL, trust_hash TEXT NOT NULL, commands TEXT NOT NULL, run_ids TEXT NOT NULL,
        verdict TEXT NOT NULL, created TEXT NOT NULL);
    CREATE TRIGGER verifications_no_update BEFORE UPDATE ON verifications
        BEGIN SELECT RAISE(ABORT,'verification records are immutable'); END;
    CREATE TRIGGER verifications_no_delete BEFORE DELETE ON verifications
        BEGIN SELECT RAISE(ABORT,'verification records are immutable'); END;
    CREATE TABLE release_checks(
        id INTEGER PRIMARY KEY, task_id TEXT, repository TEXT NOT NULL, sha TEXT NOT NULL,
        source TEXT NOT NULL, required TEXT NOT NULL, observed TEXT NOT NULL, verdict TEXT NOT NULL,
        reasons TEXT NOT NULL, created TEXT NOT NULL);
    CREATE TRIGGER release_checks_no_update BEFORE UPDATE ON release_checks
        BEGIN SELECT RAISE(ABORT,'release gate records are immutable'); END;
    CREATE TRIGGER release_checks_no_delete BEFORE DELETE ON release_checks
        BEGIN SELECT RAISE(ABORT,'release gate records are immutable'); END;
    CREATE TABLE quarantine(
        id INTEGER PRIMARY KEY, task_id TEXT, kind TEXT NOT NULL, detail TEXT NOT NULL,
        created TEXT NOT NULL, resolved TEXT, resolved_by TEXT);
    """,
    # v3 (IM.04, QA03-F02): command-resource reservations held for the actual execution lifetime.
    """
    CREATE TABLE resource_reservations(
        name TEXT PRIMARY KEY, token TEXT NOT NULL, task_id TEXT, pid INTEGER NOT NULL, pid_start TEXT,
        acquired TEXT NOT NULL);
    """,
]
SCHEMA_VERSION = len(MIGRATIONS)


class Store:
    def __init__(self, path, migrations=None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self.migrations = MIGRATIONS if migrations is None else migrations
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

    def version(self):
        return self.conn.execute("PRAGMA user_version").fetchone()[0]

    def _migrate(self):
        """Forward-only, one transaction per run. An existing database is backed up first; any failure
        (including a failed integrity or foreign-key check afterwards) rolls the schema back untouched."""
        c = self.conn
        target = len(self.migrations)
        version = self.version()
        if version == target:
            return
        if version > target:
            raise HarnessError(f"state database is schema v{version}, newer than this harness (v{target})")
        backup = None
        if version > 0:
            backup = self.backup(self.path.with_name(f"{self.path.name}.v{version}.{iso().replace(':', '')}.bak"))
        c.execute("PRAGMA foreign_keys=OFF")  # ALTER-based steps; checked explicitly below
        try:
            with self.tx():
                for number in range(version, target):
                    for statement in _statements(self.migrations[number]):
                        c.execute(statement)
                    c.execute(f"PRAGMA user_version={number + 1}")
                broken = c.execute("PRAGMA foreign_key_check").fetchall()
                if broken:
                    raise HarnessError(f"migration left {len(broken)} foreign-key violation(s)")
                problems = [r[0] for r in c.execute("PRAGMA integrity_check") if r[0] != "ok"]
                if problems:
                    raise HarnessError("migration failed integrity check: " + "; ".join(problems))
        except (sqlite3.Error, sqlite3.Warning, HarnessError) as e:
            raise HarnessError(f"schema migration v{version} -> v{target} failed and was rolled back"
                               f"{f'; backup at {backup}' if backup else ''}: {e}") from e
        finally:
            c.execute("PRAGMA foreign_keys=ON")
        if version > 0:
            self.event("schema_migrated", "orchestrator", None, frm=version, to=target, backup=str(backup))

    def event(self, kind, actor="orchestrator", task_id=None, **data):
        with self.tx() as c:
            last = c.execute("SELECT hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
            prev = last[0] if last else ""
            from .executor import redact_obj
            at, body = iso(), canonical(redact_obj(data))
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

    def foreign_key_problems(self):
        return [tuple(r) for r in self.conn.execute("PRAGMA foreign_key_check").fetchall()]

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
    """Split a script into complete statements (several per line and BEGIN...END trigger bodies included)."""
    buf = ""
    for piece in script.split(";"):
        buf += piece + ";"
        if sqlite3.complete_statement(buf):
            if buf.strip(" \n\t;"):
                yield buf.strip()
            buf = ""
    if buf.strip(" \n\t;"):
        yield buf.strip()


def check_database(path):
    """Integrity and event-chain problems of a database file (for validating a backup before restoring it)."""
    path = Path(path)
    if not path.is_file():
        return [f"{path} does not exist"]
    probe = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    probe.row_factory = sqlite3.Row
    try:
        problems = [r[0] for r in probe.execute("PRAGMA integrity_check") if r[0] != "ok"]
        version = probe.execute("PRAGMA user_version").fetchone()[0]
        if not 1 <= version <= len(MIGRATIONS):
            problems.append(f"unknown schema version {version}")
        prev = ""
        for r in probe.execute("SELECT * FROM events ORDER BY seq"):
            if r["prev"] != prev or r["hash"] != sha([prev, r["at"], r["actor"], r["kind"], r["task_id"], r["data"]]):
                problems.append(f"event chain broken at seq {r['seq']}")
                break
            prev = r["hash"]
        return problems
    except sqlite3.Error as e:
        return [f"not a readable harness database: {e}"]
    finally:
        probe.close()


def backup_identity(path):
    """(project_id, owner public key) recorded in a database file."""
    probe = sqlite3.connect(f"file:{Path(path).as_posix()}?mode=ro", uri=True)
    try:
        meta = dict(probe.execute("SELECT key, value FROM meta").fetchall())
        record = json.loads(meta.get("trust_record", "null")) or {}
        return (record.get("record") or {}).get("project"), json.loads(meta.get("owner_public", "null"))
    except sqlite3.Error:
        return None, None
    finally:
        probe.close()


def _owner_fp(record):
    from .authz import fingerprint, public_from_json
    try:
        return fingerprint(public_from_json(record))
    except Exception:  # malformed identity is a rejection, not a crash
        return None


def restore(store, backup, project_id=None, owner_public=None):
    """Replace the live database with a validated backup (D6). The backup must name this project and be bound
    to the expected owner key: the live database's key or, when the live database has none yet, the key of
    the owner performing the restore (`owner_public`). A backup without an identity is refused.
    The current file is kept beside it first."""
    problems = check_database(backup)
    current = store.get_meta("trust_record") or {}
    project_id = project_id or (current.get("record") or {}).get("project")
    expected_owner = store.get_meta("owner_public") or owner_public
    if not problems:
        their_project, their_owner = backup_identity(backup)
        if not their_project or not their_owner:
            problems.append("backup has no project/owner identity (never trusted, or identity rows removed)")
        elif project_id is None or their_project != project_id:
            problems.append(f"backup belongs to project {their_project!r}, not {project_id!r}")
        elif expected_owner is None:
            problems.append("cannot tell which owner key the backup must be bound to; restore as the owner")
        elif _owner_fp(their_owner) is None or _owner_fp(their_owner) != _owner_fp(expected_owner):
            problems.append("backup is bound to a different owner key")
    if problems:
        raise HarnessError("backup rejected: " + "; ".join(problems))
    keep = store.backup(store.path.with_name(f"{store.path.name}.before-restore.{iso().replace(':', '')}.bak"))
    source = sqlite3.connect(Path(backup))
    try:
        source.backup(store.conn)
    finally:
        source.close()
    return keep
