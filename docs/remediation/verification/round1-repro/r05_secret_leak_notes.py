"""The stored handoff body is redacted, but text copied from the handoff into tasks.note, the event log and
approvals.reason is not: continuation recovery_instructions, blockers, required_human_decisions, review findings."""
from common import *

TOKEN = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"

class R(Case):
    def test(self):
        h = self.project([agent("t1", ["a.txt"], ["chk"])], {"chk": command("a.txt")})
        body = self.implement(h, "t1", "a1", {"a.txt": "ok\n"}, submit=False)
        body.update(status="continue", recovery_instructions=f"next: export GITHUB_TOKEN={TOKEN} and rerun",
                    requires_human=True, required_human_decisions=[f"rotate {TOKEN}?"])
        h.submit(body)
        db = sqlite3.connect(h.store.path)
        def hits(sql):
            return sum(TOKEN in str(v) for row in db.execute(sql) for v in row)
        print("token in handoffs.body :", hits("SELECT body FROM handoffs"))
        print("token in tasks.note    :", hits("SELECT note FROM tasks"))
        print("token in events.data   :", hits("SELECT data FROM events"))
        print("token in approvals     :", hits("SELECT reason FROM approvals"))
        from harness import report, context
        try:
            exp = json.dumps(report.export(h)); print("token in export        :", TOKEN in exp)
        except Exception as e:
            print("export error", e)
        # blocked status -> blockers into note
        body2 = self.implement(h, "t1", "a2", {"a.txt": "ok2\n"}, submit=False)
        body2.update(status="blocked", blockers=[f"password={TOKEN}x but also raw {TOKEN}"])
        h.submit(body2)
        print("after blocked handoff, token in tasks.note:", hits("SELECT note FROM tasks"))
        try:
            p = context.build(h, "t1"); txt = open(p, encoding="utf-8").read() if os.path.exists(str(p)) else str(p)
            print("token in context packet:", TOKEN in txt)
        except Exception as e:
            print("packet:", type(e).__name__, e)

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
