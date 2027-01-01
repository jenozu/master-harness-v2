"""Approval forgery attempts (expected to hold) + check whether the signed trust_hash is enforced."""
from common import *
from harness.util import canonical

class R(Case):
    def test(self):
        h = self.project([agent("t1", ["a.txt"], ["chk"], approvals=["deploy"])], {"chk": command("a.txt")})
        self.implement(h, "t1", "a1", {"a.txt": "ok\n"})
        h.verify("t1")
        t = h.task("t1"); head = t["head_sha"]
        print("state:", t["state"])
        a = h.store.one("SELECT * FROM approvals WHERE task_id='t1'")
        db = sqlite3.connect(h.store.path, isolation_level=None)
        # 1. row edited to approved, no signature
        db.execute("UPDATE approvals SET status='approved' WHERE id=?", (a["id"],))
        print("1 unsigned approved row authorizes:", h.authorized("deploy", "t1", head))
        # 2. intruder signs the right payload
        p = authz.approval_payload(h.project.id, a, "approved", None, h.project.trust_hash())
        db.execute("UPDATE approvals SET payload=?,signature=? WHERE id=?", (canonical(p), INTRUDER.sign(p), a["id"]))
        print("2 intruder-signed row authorizes:", h.authorized("deploy", "t1", head))
        db.execute("UPDATE approvals SET status='pending',payload=NULL,signature=NULL WHERE id=?", (a["id"],))
        # 3. owner approves with expiry; then expiry stripped from row
        h.decide(a["id"], True, OWNER, expires_in=3600) if False else None
        # decide on a fresh pending approval but keep task in AWAITING_APPROVAL; do it via library
        p = authz.approval_payload(h.project.id, a, "approved", "2026-01-01T00:00:00+00:00", h.project.trust_hash())
        db.execute("UPDATE approvals SET status='approved',expires_at=?,payload=?,signature=? WHERE id=?",
                   ("2026-01-01T00:00:00+00:00", canonical(p), OWNER.sign(p), a["id"]))
        print("3a owner-signed but expired authorizes:", h.authorized("deploy", "t1", head))
        db.execute("UPDATE approvals SET expires_at=NULL WHERE id=?", (a["id"],))
        print("3b expiry removed from row authorizes:", h.authorized("deploy", "t1", head))
        # 4. owner-signed for this head, then row checkpoint moved to ''
        p = authz.approval_payload(h.project.id, a, "approved", None, h.project.trust_hash())
        db.execute("UPDATE approvals SET expires_at=NULL,payload=?,signature=? WHERE id=?", (canonical(p), OWNER.sign(p), a["id"]))
        print("4a valid owner approval authorizes:", h.authorized("deploy", "t1", head))
        db.execute("UPDATE approvals SET checkpoint='' WHERE id=?", (a["id"],))
        print("4b same row with checkpoint '' authorizes '' :", h.authorized("deploy", "t1", ""))
        db.execute("UPDATE approvals SET checkpoint=? WHERE id=?", (head, a["id"]))
        # 5. payload signed with a stale trust hash (owner signed under a config that is no longer trusted)
        p = authz.approval_payload(h.project.id, a, "approved", None, "0" * 64)
        db.execute("UPDATE approvals SET payload=?,signature=? WHERE id=?", (canonical(p), OWNER.sign(p), a["id"]))
        print("5 approval signed for trust_hash 000..0 (not current", h.project.trust_hash()[:8], ") authorizes:",
              h.authorized("deploy", "t1", head))

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
