"""D14 variants: malformed shapes outside the element-type check.
(a) reviewer handoff with verdict=reject and findings=5 (int) -> TypeError after _validate;
(b) deeply nested known_limitations (list of list of ...) -> RecursionError; is a rejection recorded?"""
from common import *
from pathlib import Path

class R(Case):
    def rejections(self, h):
        return h.store.one("SELECT COUNT(*) n FROM handoffs WHERE accepted=0")["n"]

    def test_a_findings_int(self):
        h = self.project([agent("t1", ["a.txt"], ["chk"], review=True)], {"chk": command("a.txt")})
        self.implement(h, "t1", "a1", {"a.txt": "ok\n"})
        h.verify("t1")
        print("[a] after checks:", h.task("t1")["state"], "checks_passed", h.task("t1")["checks_passed"])
        c = h.claim("t1", "rev-1"); body = h.template("t1"); body.update(verdict="reject", findings=5)
        try:
            h.submit(body); print("[a] accepted; state", h.task("t1")["state"])
        except Exception as e:
            print(f"[a] {type(e).__name__} escaped submit: {e} | rejections recorded: {self.rejections(h)} "
                  f"| claim still active: {bool(h.live_claim('t1'))} | state: {h.task('t1')['state']}")

    def test_b_deep_nesting(self):
        h = self.project([agent("t1", ["a.txt"], ["chk"])], {"chk": command("a.txt")})
        body = self.implement(h, "t1", "a1", {"a.txt": "ok\n"}, submit=False)
        depth = 3000
        text = '{"x": ' + "[" * depth + "]" * depth + "}"
        try:
            nested = json.loads(text)["x"]; print(f"[b] json.loads accepts depth {depth}")
        except RecursionError:
            print(f"[b] json.loads refuses depth {depth}"); nested = None
            for d in (900, 950):
                pass
        if nested is None:
            return
        body["known_limitations"] = nested
        try:
            h.submit(body); print("[b] accepted; state", h.task("t1")["state"])
        except Exception as e:
            print(f"[b] {type(e).__name__} escaped submit | rejections recorded: {self.rejections(h)} | state: {h.task('t1')['state']}")

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
