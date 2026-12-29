"""db.restore / `harness restore` validate only integrity, schema version and the event chain. A backup of a
different project, bound to a different owner key, is accepted; afterwards the INTRUDER key controls this project."""
from common import *
from pathlib import Path
import shutil
from harness import db as dbmod

class R(Case):
    def test(self):
        h = self.project([agent("t1", ["a.txt"], ["chk"])], {"chk": command("a.txt")})
        print("project A owner:", h.owner.fingerprint(), "== OWNER", h.owner.fingerprint() == OWNER.fingerprint)
        # attacker-made project B elsewhere, trusted by INTRUDER
        other = self.tmp / "evil"
        init_repo(other, {"check.py": "x", ".gitignore": ".harness/\n"})
        (other / ".harness").mkdir()
        for n, b in {"project.json": {"schema_version": 1, "project_id": "evil"}, "commands.json": {"commands": {}},
                     "plan.json": {"phases": [{"id": "1"}], "tasks": []}}.items():
            (other / ".harness" / n).write_text(json.dumps(b))
        hb = Harness(other); hb.trust(INTRUDER); bk = hb.store.backup(self.tmp / "evil-backup.db"); hb.close()
        print("check_database(foreign backup):", dbmod.check_database(bk))
        dbmod.restore(h.store, bk)          # what cmd_restore does after owner_key()
        h2 = self.open()
        print("after restore, bound owner:", h2.owner.fingerprint(), "== INTRUDER", h2.owner.fingerprint() == INTRUDER.fingerprint)
        try:
            h2.trust(OWNER); print("OWNER can still trust: yes")
        except Exception as e:
            print("OWNER trust now refused:", e)
        h2.trust(INTRUDER)
        print("INTRUDER trusted project A:", h2.trusted(), "tasks:", h2.states())

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
