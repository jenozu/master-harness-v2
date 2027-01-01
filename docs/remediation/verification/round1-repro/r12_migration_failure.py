"""A failing migration step must roll back and leave the database usable at its old version."""
import sys, tempfile, sqlite3; sys.path.insert(0, "/tmp/iv")
from pathlib import Path
from harness import db
p = Path(tempfile.mkdtemp()) / "state.db"
s = db.Store(p); s.set_meta("x", 1); s.event("e"); s.close()
bad = db.MIGRATIONS + ["CREATE TABLE ok_one(a); ALTER TABLE tasks ADD COLUMN z; CREATE TABLE ok_one(b);"]
try:
    db.Store(p, migrations=bad)
except Exception as e:
    print("failed as expected:", str(e)[:120])
s = db.Store(p)
print("version after failure:", s.version(), "meta x:", s.get_meta("x"), "integrity:", s.integrity())
print("leftover table ok_one:", s.one("SELECT name FROM sqlite_master WHERE name='ok_one'"))
print("leftover column z:", [r["name"] for r in s.all("PRAGMA table_info(tasks)") if r["name"] == "z"])
print("backups:", sorted(x.name for x in p.parent.iterdir()))
# future version
c = sqlite3.connect(p); c.execute("PRAGMA user_version=99"); c.close()
try:
    db.Store(p)
except Exception as e:
    print("newer schema:", e)
