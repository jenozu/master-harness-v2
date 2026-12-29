"""Handoff validation edge cases."""
from common import *
from harness.util import Refused
from pathlib import Path

class R(Case):
    def setUp(self):
        super().setUp()
        self.h = self.project([agent("t1", ["src/**"], ["chk"])], {"chk": command("README.md")})

    def body(self, files):
        return self.implement(self.h, "t1", "a1", files, submit=False)

    def attempt(self, label, body):
        try:
            self.h.submit(body); print(f"{label}: ACCEPTED -> {self.h.task('t1')['state']}")
        except Refused as e:
            print(f"{label}: refused ({str(e)[:70]})")
        except Exception as e:
            n = self.h.store.one("SELECT COUNT(*) n FROM handoffs")["n"]
            print(f"{label}: {type(e).__name__} escaped submit (not a Refused; rejection rows recorded={n}): {e}")

    def test_case_folded_scope(self):
        b = self.body({"SRC/evil.py": "x\n"})
        print("committed:", b["changed_files"])
        self.attempt("scope src/** with file SRC/evil.py", b)

    def test_unhashable_changed_files(self):
        b = self.body({"src/a.py": "x\n"}); b["changed_files"] = [{"x": 1}]
        self.attempt("changed_files=[{...}]", b)

    def test_evidence_formats(self):
        b = self.body({"src/a.py": "x\n"})
        for ev in ("run-run-1", "-1", "١", 1.0, None, "run-000001x"):
            bb = dict(b, evidence_ids=[ev]); self.attempt(f"evidence {ev!r}", bb)

    def test_bool_generation(self):
        b = self.body({"src/a.py": "x\n"}); b["assignment_generation"] = True
        self.attempt("generation=True", b)
        b["assignment_generation"] = 0
        self.attempt("generation=0", b)

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
