"""git run with the exact environment a manifest command gets (executor.environment) tries to push to a local
bare repository through different URL spellings. pushInsteadOf only covers fixed prefixes."""
import os, shutil, subprocess, sys
sys.path.insert(0, "/tmp/iv")
from harness.executor import environment
from harness.config import COMMAND_DEFAULTS

base = "/tmp/pushtest"; shutil.rmtree(base, ignore_errors=True); os.makedirs(base)
run = lambda *a, **k: subprocess.run(a, capture_output=True, text=True, **k)
run("git", "init", "-q", "--bare", "-b", "main", f"{base}/bare.git")
run("git", "init", "-q", "-b", "main", f"{base}/work")
os.makedirs(f"{base}/work/sub")
open(f"{base}/work/f", "w").write("x")
run("git", "-C", f"{base}/work", "add", "f")
run("git", "-C", f"{base}/work", "-c", "user.name=a", "-c", "user.email=a@b", "commit", "-qm", "c")
env, _ = environment({**COMMAND_DEFAULTS, "argv": ["x"]}, {})
forms = ["/tmp/pushtest/bare.git", "../bare.git", "file:///tmp/pushtest/bare.git",
         "sub/../../bare.git", "FILE:///tmp/pushtest/bare.git", "File:///tmp/pushtest/bare.git"]
for i, url in enumerate(forms):
    r = run("git", "push", url, f"HEAD:refs/heads/b{i}", cwd=f"{base}/work", env=env)
    landed = run("git", "--git-dir", f"{base}/bare.git", "rev-parse", "--verify", "-q", f"refs/heads/b{i}").returncode == 0
    print(f"{url!r:40} exit={r.returncode} branch_created_in_bare={landed}  {r.stderr.strip().splitlines()[-1] if r.stderr.strip() else ''}")
# remote configured with a relative-without-dot URL
run("git", "-C", f"{base}/work", "remote", "add", "origin", "sub/../../bare.git")
r = run("git", "push", "origin", "HEAD:refs/heads/viaremote", cwd=f"{base}/work", env=env)
landed = run("git", "--git-dir", f"{base}/bare.git", "rev-parse", "--verify", "-q", "refs/heads/viaremote").returncode == 0
print(f"remote origin=sub/../../bare.git exit={r.returncode} branch_created_in_bare={landed}")
