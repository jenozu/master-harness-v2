"""D9 / COR-06 variants: the reserved branch `harness/<project>/<task>` (or `...@<repo>`) is created BEFORE the
harness creates the worktree (e.g. by another task's agent running `git branch` in its own worktree - refs are
shared). ensure_worktree() adds a worktree on the existing branch without checking its head, and for a fresh task
the planted head becomes base_sha, so the planted commit is invisible to scope and protected-path checks.
(a) AGENT task (primary worktree), planted commit touches a protected path + an out-of-scope file.
(b) SCRIPT task (primary worktree), planted commit makes the failing baseline pass.
(c) cross-repo integration worktree (@api), planted commit fixes the api check."""
from common import *
from support import CHECK
from pathlib import Path

def plant(repo, branch, files, msg="planted"):
    base = gitops.rev(repo)
    tmp = Path(str(repo) + ".plant"); gitops.git(repo, "worktree", "add", "-q", "--detach", str(tmp), base)
    for n, t in files.items():
        (tmp / n).parent.mkdir(parents=True, exist_ok=True); (tmp / n).write_text(t)
    gitops.git(tmp, "add", "-A"); gitops.git(tmp, *gitops.IDENTITY, "commit", "-qm", msg)
    head = gitops.rev(tmp)
    gitops.git(repo, "branch", branch, head)            # what any agent can do from its own worktree
    gitops.git(repo, "worktree", "remove", "--force", str(tmp))
    return head

class R(Case):
    def test_a_agent_primary(self):
        h = self.project([agent("B", ["b.txt"], ["chk"])], {"chk": command("README.md")})
        planted = plant(self.root, "harness/synthetic/B",
                        {".github/workflows/ci.yml": "on: push # weakened\n", "src/backdoor.py": "evil\n"})
        self.implement(h, "B", "honest-agent", {"b.txt": "b\n"})
        t = h.task("B")
        if t["state"] == "AWAITING_VERIFICATION": h.verify("B")
        t = h.task("B")
        tree = gitops.git(self.root, "ls-tree", "-r", "--name-only", t["head_sha"]).split()
        print("[a] state:", t["state"], "| base_sha == planted:", t["base_sha"] == planted,
              "| approvals:", [a["operation"] for a in h.store.all("SELECT operation FROM approvals")],
              "| accepted head contains:", [f for f in tree if f in (".github/workflows/ci.yml", "src/backdoor.py")],
              "| quarantine rows:", h.store.one("SELECT COUNT(*) n FROM quarantine")["n"])

    def test_b_script_primary(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["chk"]}], {"chk": command("README.md")},
                         files={"README.md": "BUG\n"})  # baseline fails its check
        planted = plant(self.root, "harness/synthetic/S", {"README.md": "fixed\n"})
        summary, _ = self.schedule(h)
        t = h.task("S")
        print("[b] baseline README:", gitops.git(self.root, "show", "HEAD:README.md"), "| state:", t["state"],
              "| verified head == planted:", t["head_sha"] == planted)

    def test_c_integration(self):
        init_repo(self.tmp / "api", {"server.txt": "BUG\n", "check.py": CHECK})
        h = self.project([{"id": "INT", "phase": "1", "type": "SCRIPT", "verify": ["a"], "repositories": ["api"]}],
                         {"a": {**command("server.txt"), "repository": "api"}},
                         config={"repositories": {"main": {"path": "."}, "api": {"path": "../api"}}})
        planted = plant(self.tmp / "api", "harness/synthetic/INT@api", {"server.txt": "fixed\n"})
        self.schedule(h)
        v = verification.latest(h, "INT")
        print("[c] api baseline server.txt:", gitops.git(self.tmp / "api", "show", "HEAD:server.txt"),
              "| state:", h.task("INT")["state"], "| verified api checkpoint == planted:",
              v and json.loads(v["checkpoints"]).get("api") == planted)

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=0)
