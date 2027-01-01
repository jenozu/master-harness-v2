"""A review=true task with verify=[] never runs the mandatory checks that verify()/required_checks would add
(tier>=4 'every mandatory check'); the reviewer's approval alone records a PASSED verification with no runs."""
from common import *

class R(Case):
    def test(self):
        cmds = {"gate": command("app.txt", mandatory=True)}   # fails if app.txt contains BUG
        h = self.project([agent("t1", ["app.txt"], [], review=True, tier=4)], cmds,
                         files={"app.txt": "fine\n"})
        # what verify() would have run:
        print("required_checks for t1 (tier 4):", h.required_checks("t1", h.task("t1")["spec"], {"main": self.root}))
        self.implement(h, "t1", "author", {"app.txt": "BUG\n"})
        print("after handoff:", h.task("t1")["state"], "checks_passed=", h.task("t1")["checks_passed"])
        c = h.claim("t1", "reviewer-x")
        print("reviewer claim role:", c["role"])
        body = h.template("t1"); body["verdict"] = "approve"
        h.submit(body)
        t = h.task("t1")
        v = verification.latest(h, "t1")
        print("final state:", t["state"])
        print("verification row: commands=", v["commands"], "run_ids=", v["run_ids"], "verdict=", v["verdict"])
        print("runs executed for gate:", h.store.all("SELECT id,status FROM runs WHERE command_id='gate'"))
        r = h.executor.run("gate", {"main": Path(t["worktree"])}, None, reuse=False)
        print("running gate manually at accepted head:", r["status"])

from pathlib import Path
if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
