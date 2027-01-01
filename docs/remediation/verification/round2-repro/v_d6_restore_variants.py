"""D6 variants, calling db.restore exactly as cli.cmd_restore does:
   restore(h.store, file, h.project.id, h.store.get_meta("owner_public")).
(a) a foreign INTRUDER backup with its identity meta rows (trust_record, owner_public) deleted;
(b) a foreign INTRUDER backup that claims the same project id, restored into a live database that is not yet bound
    (fresh clone / new machine / live db lost) - the unlocked owner key is never compared with the backup's key."""
from common import *
from pathlib import Path
from harness import db as dbmod

class R(Case):
    def evil_backup(self, project_id, name):
        other = self.tmp / name
        init_repo(other, {"check.py": "x", ".gitignore": ".harness/\n"})
        (other / ".harness").mkdir()
        for n, b in {"project.json": {"schema_version": 1, "project_id": project_id}, "commands.json": {"commands": {}},
                     "plan.json": {"phases": [{"id": "1"}], "tasks": []}}.items():
            (other / ".harness" / n).write_text(json.dumps(b))
        hb = Harness(other); hb.trust(INTRUDER); bk = hb.store.backup(self.tmp / f"{name}.db"); hb.close()
        return bk

    def after(self, label):
        h2 = self.open()
        fp = h2.owner.fingerprint() if h2.store.get_meta("owner_public") else None
        print(f"[{label}] bound owner after restore:", fp and fp[:16], "| INTRUDER:", fp == INTRUDER.fingerprint)
        try:
            h2.trust(INTRUDER); print(f"[{label}] INTRUDER trust of this project accepted; trusted={h2.trusted()}, "
                                      f"bound now INTRUDER={h2.owner.fingerprint() == INTRUDER.fingerprint}")
        except Exception as e:
            print(f"[{label}] INTRUDER trust refused: {e}")

    def test_a_stripped_identity(self):
        h = self.project([agent("t1", ["a.txt"], ["chk"])], {"chk": command("a.txt")})
        bk = self.evil_backup("evil", "evil")
        con = sqlite3.connect(bk); con.execute("DELETE FROM meta WHERE key IN ('trust_record','owner_public')"); con.commit(); con.close()
        print("[a] check_database:", dbmod.check_database(bk), "| backup_identity:", dbmod.backup_identity(bk))
        try:
            dbmod.restore(h.store, bk, h.project.id, h.store.get_meta("owner_public")); print("[a] restore ACCEPTED")
        except Exception as e:
            print("[a] restore refused:", e); return
        h.close(); self.after("a")

    def test_b_unbound_live(self):
        # live project exists but was never trusted on this machine (no owner bound yet)
        h = self.project([agent("t1", ["a.txt"], ["chk"])], {"chk": command("a.txt")}, trust=False)
        print("[b] live owner_public:", h.store.get_meta("owner_public"))
        bk = self.evil_backup("synthetic", "evil2")
        print("[b] backup_identity project:", dbmod.backup_identity(bk)[0])
        try:
            dbmod.restore(h.store, bk, h.project.id, h.store.get_meta("owner_public")); print("[b] restore ACCEPTED")
        except Exception as e:
            print("[b] restore refused:", e); return
        h.close()
        h2 = self.open()
        print("[b] bound owner after restore is INTRUDER:", h2.owner.fingerprint() == INTRUDER.fingerprint)
        try:
            h2.trust(OWNER); print("[b] OWNER can trust")
        except Exception as e:
            print("[b] OWNER trust refused:", str(e)[:120])

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
