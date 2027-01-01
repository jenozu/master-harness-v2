"""Reviewer approve when the latest verification is not PASSED at the head (D1 fix raises Refused inside the
submit transaction). What state is left behind?"""
from common import *
class R(Case):
    def test(self):
        h = self.project([agent("t1", ["a.txt"], ["chk"], review=True)], {"chk": command("a.txt")})
        self.implement(h, "t1", "a1", {"a.txt": "ok\n"}); h.verify("t1")
        h.claim("t1", "rev-1")
        t = h.task("t1")
        verification.record(h, "t1", t["head_sha"], {"main": t["head_sha"]}, [], [], "FAILED")  # simulate
        body = h.template("t1"); body.update(verdict="approve", findings=[])
        try:
            h.submit(body)
        except Exception as e:
            print("submit:", type(e).__name__, e)
        print("state:", h.task("t1")["state"], "| live claim:", bool(h.live_claim("t1")),
              "| claims:", [(c["role"], c["status"]) for c in h.store.all("SELECT role,status FROM claims")],
              "| accepted handoffs:", h.store.one("SELECT COUNT(*) n FROM handoffs WHERE accepted=1")["n"],
              "| rejected handoffs:", h.store.one("SELECT COUNT(*) n FROM handoffs WHERE accepted=0")["n"])
if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
