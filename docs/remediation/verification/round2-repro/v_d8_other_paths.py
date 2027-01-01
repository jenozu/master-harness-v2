"""D8 variant: other text paths from a handoff into state.db.
(a) a rejected handoff's *reason* echoes agent text (evidence id) into handoffs.reason, which is not redacted;
(b) continuation note is truncated to 1500 chars BEFORE redaction, so a token straddling the cut leaves a prefix."""
from common import *
TOKEN = "ghp_" + "A1b2C3d4E5f6G7h8I9j0" * 2
class R(Case):
    def dump(self, h):
        return json.dumps([h.store.all(f"SELECT * FROM {t}") for t in ("tasks", "events", "approvals", "handoffs", "claims", "quarantine")])
    def test_a_reason(self):
        h = self.project([agent("t1", ["a.txt"], ["chk"])], {"chk": command("a.txt")})
        body = self.implement(h, "t1", "a1", {"a.txt": "ok\n"}, submit=False)
        try:
            h.submit({**body, "evidence_ids": [TOKEN]})
        except Exception as e:
            print("[a] refused:", str(e)[:60], "...")
        d = self.dump(h)
        print("[a] token in db dump:", TOKEN in d, "| where:", [r["reason"][:40] for r in h.store.all("SELECT reason FROM handoffs") if TOKEN in r["reason"]])
    def test_b_truncation(self):
        h = self.project([agent("t1", ["a.txt"], ["chk"])], {"chk": command("a.txt")})
        body = self.implement(h, "t1", "a1", {"a.txt": "ok\n"}, submit=False)
        instr = "x" * 1480 + " " + TOKEN
        h.submit({**body, "status": "continue", "recovery_instructions": instr})
        note = h.task("t1")["note"]
        frag = TOKEN[:19]
        print("[b] stored note tail:", repr(note[-30:]), "| token prefix", repr(frag), "stored:", frag in note)
if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
