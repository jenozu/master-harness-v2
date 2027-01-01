"""D1 variants: review task with verify=[] and tier 4 / impact widening; check the mandatory check now runs
via the scheduler path, and that a passing case still completes through a review (no regression)."""
from common import *
GATE_FAIL = "import sys; print('gate fails'); sys.exit(1)\n"
class R(Case):
    def test_a_failing_gate_scheduler(self):
        h = self.project([agent("t1", ["a.txt"], [], review=True, tier=4)],
                         {"gate": {"argv": ["{python}", "gate.py"], "mandatory": True}}, files={"gate.py": GATE_FAIL})
        self.implement(h, "t1", "a1", {"a.txt": "x\n"})
        from harness.scheduler import Scheduler
        from harness.adapters import ManualAdapter
        s = Scheduler(h, {"manual": ManualAdapter("manual")}, log=lambda *_: None); out = s.run()
        print("[a] tier-4 review, failing mandatory gate -> state", h.task("t1")["state"], "| runs:",
              [(r["command_id"], r["status"]) for r in h.store.all("SELECT command_id,status FROM runs")])
    def test_b_passing_then_review(self):
        h = self.project([agent("t1", ["a.txt"], [], review=True, tier=4)],
                         {"gate": {**command("README.md"), "mandatory": True}})
        self.implement(h, "t1", "a1", {"a.txt": "x\n"}); h.verify("t1")
        print("[b] after checks:", h.task("t1")["state"], "checks_passed", h.task("t1")["checks_passed"])
        h.claim("t1", "rev-1"); body = h.template("t1"); body.update(verdict="approve", findings=[]); h.submit(body)
        print("[b] after review:", h.task("t1")["state"])
if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
