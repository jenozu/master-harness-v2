"""D5 variants: other routes from a command's (inherited, unmodified) environment to update a local repository.
Uses the exact environment executor.environment() gives a manifest command; the environment is NOT modified."""
import os, shutil, subprocess, sys
sys.path.insert(0, "/tmp/iv2")
from harness.executor import environment
from harness.config import COMMAND_DEFAULTS

base = "/tmp/pushtest2"; shutil.rmtree(base, ignore_errors=True); os.makedirs(base)
run = lambda *a, **k: subprocess.run(a, capture_output=True, text=True, **k)
run("git", "init", "-q", "--bare", "-b", "main", f"{base}/bare.git")
run("git", "init", "-q", "-b", "main", f"{base}/work")
open(f"{base}/work/f", "w").write("x")
run("git", "-C", f"{base}/work", "add", "f")
run("git", "-C", f"{base}/work", "-c", "user.name=a", "-c", "user.email=a@b", "commit", "-qm", "c")
env, _ = environment({**COMMAND_DEFAULTS, "argv": ["x"]}, {})
W = f"{base}/work"
landed = lambda ref: run("git", "--git-dir", f"{base}/bare.git", "rev-parse", "--verify", "-q", f"refs/heads/{ref}").returncode == 0
def show(label, r, ref):
    tail = (r.stderr.strip().splitlines() or [""])[-1]
    print(f"{label:62} exit={r.returncode} landed={landed(ref)}  {tail[:90]}")

show("git send-pack <abs path> HEAD:refs/heads/sp", run("git", "send-pack", f"{base}/bare.git", "HEAD:refs/heads/sp", cwd=W, env=env), "sp")
show("git -c remote.x.url=.. -c remote.x.pushurl=<abs> push x", run("git", "-c", f"remote.x.url={base}/bare.git", "-c",
     f"remote.x.pushurl={base}/bare.git", "push", "x", "HEAD:refs/heads/pu", cwd=W, env=env), "pu")
run("git", "-C", W, "remote", "add", "origin", f"{base}/bare.git")
run("git", "-C", W, "config", "remote.origin.pushurl", f"{base}/bare.git")
show("repo config remote.origin.pushurl=<abs>, git push origin", run("git", "push", "origin", "HEAD:refs/heads/rc", cwd=W, env=env), "rc")
show("git push --receive-pack=git-receive-pack <abs>", run("git", "push", "--receive-pack=git-receive-pack", f"{base}/bare.git", "HEAD:refs/heads/rp", cwd=W, env=env), "rp")
# 'push' by fetching into the target from the work repo (target-side fetch; no push URL involved)
show("git -C bare.git fetch <work> HEAD:refs/heads/fe", run("git", "-C", f"{base}/bare.git", "fetch", W, "HEAD:refs/heads/fe", env=env), "fe")
run("git", "-C", W, "bundle", "create", f"{base}/b.bundle", "HEAD", env=env)
show("git bundle create + git -C bare.git fetch bundle", run("git", "-C", f"{base}/bare.git", "fetch", f"{base}/b.bundle", "HEAD:refs/heads/bu", env=env), "bu")
