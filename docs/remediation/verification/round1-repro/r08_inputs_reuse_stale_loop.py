"""With `inputs`, the evidence key ignores files outside the inputs, so verify() reuses a PASSED run recorded at
another commit. verify() then sees 'evidence for another checkpoint' and discards its own result: STALE forever."""
from common import *

class R(Case):
    def test(self):
        cmds = {"chk": command("README.md", inputs=["README.md", "check.py"])}
        h = self.project([agent("t1", ["docs/a.txt"], ["chk"]), agent("t2", ["docs/b.txt"], ["chk"])], cmds)
        self.implement(h, "t1", "a1", {"docs/a.txt": "a\n"})
        print("t1:", h.task("t1")["state"])
        self.implement(h, "t2", "a2", {"docs/b.txt": "b\n"})
        for i in range(4):
            st = h.task("t2")["state"]
            if st != "AWAITING_VERIFICATION":
                break
            print("verify t2 attempt", i + 1, "->", h.verify("t2"), "| state", h.task("t2")["state"],
                  "| note", h.task("t2")["note"][:90])
        print("runs:", h.store.all("SELECT id,task_id,status FROM runs"))
        # the scheduler does the same thing every cycle
        out, _ = self.schedule(h)
        print("scheduler outcome:", out["outcome"], [w for w in out["waiting"]])

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
