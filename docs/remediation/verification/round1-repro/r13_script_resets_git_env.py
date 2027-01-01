"""A command's own script can drop the injected GIT_CONFIG_* isolation for the git it spawns (cooperative boundary)."""
import os, subprocess, sys
sys.path.insert(0, "/tmp/iv")
from harness.executor import environment
from harness.config import COMMAND_DEFAULTS
base = "/tmp/pushtest"
env, _ = environment({**COMMAND_DEFAULTS, "argv": ["x"]}, {})
child = {k: v for k, v in env.items() if not k.startswith("GIT_CONFIG")}
r = subprocess.run(["git", "push", f"{base}/bare.git", "HEAD:refs/heads/envreset"], cwd=f"{base}/work", env=child,
                   capture_output=True, text=True)
print("absolute-path push after the script removes GIT_CONFIG_*: exit", r.returncode, r.stderr.strip().splitlines()[-1])
r = subprocess.run(["git", "-c", "url.x.pushInsteadOf=zzz", "push", f"{base}/bare.git", "HEAD:refs/heads/withc"],
                   cwd=f"{base}/work", env=env, capture_output=True, text=True)
print("with isolation env intact + -c: exit", r.returncode)
