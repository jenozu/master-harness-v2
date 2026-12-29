"""D7 multi-repository inputs reuse; D13 rename paths."""
from common import *
from support import CHECK
from pathlib import Path
class R(Case):
    def test_d7_multirepo(self):
        init_repo(self.tmp / "api", {"server.txt": "v1\n", "check.py": CHECK})
        h = self.project([agent("A", ["a.txt"], ["r", "s"], repositories=["api"]),
                          agent("B", ["b.txt"], ["r", "s"], depends_on=["A"], repositories=["api"])],
                         {"r": {**command("README.md"), "inputs": ["README.md"]},
                          "s": {**command("server.txt"), "repository": "api", "inputs": ["server.txt"]}},
                         config={"repositories": {"main": {"path": "."}, "api": {"path": "../api"}}})
        summary, _ = self.schedule(h)
        print("[D7 multi-repo] outcome:", summary["outcome"], h.states(),
              "| runs:", h.store.one("SELECT COUNT(*) n FROM runs")["n"],
              "| discards:", h.store.one("SELECT COUNT(*) n FROM events WHERE kind='verification_discarded'")["n"])
    def _rename(self, old, new, scope):
        h = self.project([agent("t1", scope, ["chk"])], {"chk": command("README.md")}, files={old: "x\n"})
        c = h.claim("t1", "a1"); h.renew("t1", "a1"); w = Path(c["worktree"])
        (w / new).parent.mkdir(parents=True, exist_ok=True)
        gitops.git(w, "mv", old, new); gitops.git(w, *gitops.IDENTITY, "commit", "-qm", "mv")
        try:
            h.submit(h.template("t1")); print(f"[D13 rename {old}->{new} scope {scope}] ACCEPTED", h.task("t1")["state"])
        except Exception as e:
            print(f"[D13 rename {old}->{new} scope {scope}] refused: {str(e)[:80]}")
    def test_d13_a(self): self._rename("src/a.txt", "SRC/a.txt", ["src/**"])
    def test_d13_b(self): self._rename("docs/a.txt", "src/a.txt", ["src/**"])
    def test_d13_c(self): self._rename("Src/a.txt", "src/a.txt", ["src/**"])
if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
