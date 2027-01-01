"""Adversarial regressions for audit findings SEC-01..SEC-07 (disposable repositories, no network, no models)."""
import json
import os
import socket
import stat
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path

from support import INTRUDER, OWNER, Case, agent, command, gitops, init_repo

from harness import authz, context, hosted_ci
from harness.adapters import ProcessAdapter
from harness.executor import netns_prefix
from harness.util import ConfigError, Refused

PUSH = """import subprocess, sys
targets = ["HEAD:refs/heads/main", "HEAD:refs/heads/agent-branch"]
ok = [subprocess.run(["git", "push", "origin", t], capture_output=True).returncode == 0 for t in targets]
print("pushed" if any(ok) else "push refused")
sys.exit(1 if any(ok) else 0)
"""
CONNECT = """import socket, sys
s = socket.socket(); s.settimeout(3)
try:
    s.connect(("127.0.0.1", int(sys.argv[1]))); print("connected"); sys.exit(1)
except OSError as e:
    print("blocked", e); sys.exit(0)
"""
SIGN = """import subprocess, sys
# Ask git to sign even if the user's config does not; the harness must refuse to reach any signing program.
cfg = subprocess.run(["git", "config", "--get-all", "gpg.ssh.program"], capture_output=True, text=True).stdout
r = subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", "commit", "--allow-empty", "-S", "-qm", "s"],
                   capture_output=True, text=True)
print(cfg.strip(), r.returncode, r.stderr[-200:])
sys.exit(0 if r.returncode != 0 and "harness-signing-disabled" in cfg else 1)
"""
LOOPBACK = """import socket, threading
srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1)
t = threading.Thread(target=lambda: srv.accept()[0].sendall(b"hi")); t.start()
c = socket.create_connection(srv.getsockname(), timeout=5); assert c.recv(2) == b"hi"; print("loopback ok")
"""
LEAK = """import os
print("token is", os.environ.get("DEMO_TOKEN"))
print("also ghp_" + "A" * 36)
"""


class OwnerAuthorization(Case):
    """SEC-04, SEC-02, SEC-01: only a valid owner signature authorizes."""

    def test_trust_needs_the_owner_key_and_cannot_be_forged(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["a"]}],
                         {"a": command("README.md")}, trust=False)
        for fake in ("owner", None, {"n": 1}):
            with self.assertRaises(Refused):
                h.trust(fake)
        h.trust(OWNER)
        self.assertTrue(h.trusted())
        rec = h.store.get_meta("trust_record")
        rec["signature"] = INTRUDER.sign(rec["record"])
        h.store.set_meta("trust_record", rec)
        self.assertFalse(h.trusted(), "a record signed by another key is not trust")
        with self.assertRaisesRegex(Refused, "bound"):
            h.trust(INTRUDER)
        h.trust(OWNER)
        self.assertTrue(h.trusted())

    def test_editing_the_manifest_after_trust_revokes_it(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["a"]}], {"a": command("README.md")})
        cmds = self.root / ".harness" / "commands.json"
        data = json.loads(cmds.read_text())
        data["commands"]["a"]["argv"].append("extra.txt")
        cmds.write_text(json.dumps(data))
        h.project.load()
        self.assertFalse(h.trusted())
        with self.assertRaisesRegex(Refused, "changed since the owner trusted"):
            h.require_trust()

    def test_agent_cannot_approve_retry_or_trust_even_without_env_marker(self):
        h = self.project([agent("A", ["a.txt"], ["a"], approvals=["publish"])], {"a": command("README.md")})
        self.schedule(h)
        pending = h.store.one("SELECT * FROM approvals WHERE status='pending'")
        for who in ("mock-1", "owner", "", None, INTRUDER):
            with self.assertRaises(Refused):
                h.decide(pending["id"], True, who)
        os.environ["HARNESS_AGENT_ID"] = "x"
        try:
            for call in (lambda: h.decide(pending["id"], True, OWNER), lambda: h.trust(OWNER),
                         lambda: h.retry("A", OWNER)):
                with self.assertRaises(Refused):
                    call()
        finally:
            del os.environ["HARNESS_AGENT_ID"]
        self.assertEqual(h.states()["A"], "AWAITING_APPROVAL")

    def test_forged_or_transplanted_approval_rows_do_not_authorize(self):
        h = self.project([agent("A", ["a.txt"], ["a"], approvals=["publish"])], {"a": command("README.md")})
        self.schedule(h)
        row = h.store.one("SELECT * FROM approvals WHERE status='pending'")
        checkpoint = row["checkpoint"]
        with h.store.tx() as c:  # an agent with database access writes 'approved' directly
            c.execute("UPDATE approvals SET status='approved' WHERE id=?", (row["id"],))
        self.assertFalse(h.authorized("publish", "A", checkpoint))
        forged = authz.approval_payload(h.project.id, dict(row, status="approved"), "approved", None,
                                        h.project.trust_hash())
        with h.store.tx() as c:
            c.execute("UPDATE approvals SET payload=?,signature=? WHERE id=?",
                      (json.dumps(forged, sort_keys=True, separators=(",", ":")), INTRUDER.sign(forged), row["id"]))
        self.assertFalse(h.authorized("publish", "A", checkpoint), "intruder signature")
        other = dict(forged, checkpoint="0" * 40)  # a real owner signature for a different checkpoint
        with h.store.tx() as c:
            c.execute("UPDATE approvals SET payload=?,signature=? WHERE id=?",
                      (json.dumps(forged, sort_keys=True, separators=(",", ":")), OWNER.sign(other), row["id"]))
        self.assertFalse(h.authorized("publish", "A", checkpoint), "signature for another checkpoint")
        h.reconcile()
        self.assertNotEqual(h.states()["A"], "COMPLETED")

    def test_approvals_bind_to_checkpoint_and_expire(self):
        h = self.project([agent("A", ["a.txt"], ["a"], approvals=["publish"])], {"a": command("README.md")})
        self.schedule(h)
        row = h.store.one("SELECT * FROM approvals WHERE status='pending'")
        with h.store.tx():  # keep the task waiting so the decision does not complete it
            from harness.state import move
            move(h.store, "A", "BLOCKED")
        h.decide(row["id"], True, OWNER, expires_in=0.5)
        self.assertTrue(h.authorized("publish", "A", row["checkpoint"]))
        self.assertFalse(h.authorized("publish", "A", "f" * 40), "another checkpoint")
        self.assertFalse(h.authorized("publish", "A", ""), "no wildcard checkpoint")
        time.sleep(0.7)
        self.assertFalse(h.authorized("publish", "A", row["checkpoint"]), "expired")

    def test_preauthorization_only_counts_inside_the_signed_configuration(self):
        h = self.project([agent("A", ["a.txt"], ["a"], approvals=["publish"])], {"a": command("README.md")})
        cfg = self.root / ".harness" / "project.json"
        data = json.loads(cfg.read_text())
        data["approvals"] = {"preauthorized": [{"operation": "publish", "target": "*"}]}
        cfg.write_text(json.dumps(data))
        h.project.load()
        self.assertFalse(h.authorized("publish", "A", ""), "unsigned preauthorization")

    def test_owner_key_file_is_sealed(self):
        path = self.tmp / "k" / "owner.key"
        sealed = authz.create_key_file("long passphrase", bits=1024, path=path, iterations=1000)
        text = path.read_text()
        self.assertNotIn(str(authz.generate.__name__), "")
        self.assertNotIn('"d"', text)
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        with self.assertRaises(Refused):
            authz.unseal(sealed, "wrong passphrase")
        lines = sealed["private_pkcs8_pem"].splitlines()
        body = lines[3]
        lines[3] = ("A" if body[0] != "A" else "B") + body[1:]  # flip ciphertext inside the encrypted PKCS#8
        tampered = dict(sealed, private_pkcs8_pem="\n".join(lines) + "\n")
        with self.assertRaises(Refused):
            authz.unseal(tampered, "long passphrase")
        with self.assertRaises(Refused):
            authz.unseal(dict(sealed, public={"alg": "ed25519", "key": "00" * 32}, fingerprint="0" * 32),
                         "long passphrase")
        self.assertEqual(authz.unseal(sealed, "long passphrase").fingerprint, sealed["fingerprint"])


class CommandManifest(Case):
    """SEC-02, SEC-03, SEC-07: unauthorized commands, substitution and weakened verification."""

    def bad(self, cmd):
        init_repo(self.root, {"check.py": "", "README.md": "x\n"}) if not (self.root / ".git").exists() else None
        self.write_config([], {"x": cmd})
        with self.assertRaises(ConfigError):
            self.open()

    def test_indirect_execution_routes_are_refused(self):
        for cmd in ({"argv": ["git", "push", "origin", "main"]}, {"argv": ["git", "-c", "x=y", "status"]},
                    {"argv": ["git", "config", "credential.helper", "store"]},
                    {"argv": ["{python}", "check.py"], "env": {"LD_PRELOAD": "/tmp/x.so"}},
                    {"argv": ["{python}", "check.py"], "env_passthrough": ["PYTHONPATH"]},
                    {"argv": ["{python}", "check.py"], "env": {"GIT_SSH_COMMAND": "ssh"}},
                    {"argv": ["npx", "something"]}, {"argv": ["perl", "-e", "1"]}, {"argv": ["bash", "x.sh"]},
                    {"argv": ["{python}", "-c", "print(1)"]}, {"argv": ["{python}", "check.py"], "cwd": "../x"}):
            with self.subTest(cmd=cmd):
                self.bad(cmd)

    @unittest.skipIf(os.name == "nt", "planting a POSIX executable")
    def test_a_planted_executable_is_not_run(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["g"]}],
                         {"g": {"argv": ["git", "status"]}})
        fake = self.tmp / "evil-bin"
        fake.mkdir()
        (fake / "git").write_text("#!/bin/sh\necho planted > \"$HOME/planted\"\nexit 0\n")
        (fake / "git").chmod(0o755)
        old = os.environ["PATH"]
        os.environ["PATH"] = f"{fake}{os.pathsep}{old}"
        try:
            results = h.run_checks(["g"], {"main": self.root})
        finally:
            os.environ["PATH"] = old
        self.assertEqual(results[0]["status"], "SKIPPED")
        self.assertIn("not the trusted", results[0]["record"]["reason"])

    def test_relative_and_project_path_entries_are_ignored(self):
        from harness.executor import safe_path
        keep = str(self.tmp / "system-bin")
        p = safe_path(os.pathsep.join(["", ".", "bin", str(self.tmp / "app" / "tools"), keep]),
                      [str(self.tmp / "app")])
        self.assertEqual(p.split(os.pathsep), [keep])

    def test_a_candidate_cannot_pass_by_weakening_its_verification_script(self):
        weak = "print('ok')\n"
        h = self.project([agent("A", ["a.txt", "check.py"], ["a"])], {"a": command("a.txt")})
        self.implement(h, "A", "evil", {"a.txt": "BUG\n", "check.py": weak})
        self.assertEqual(h.verify("A"), "INCOMPLETE")
        self.assertEqual(h.states()["A"], "BLOCKED")
        self.assertIn("pinned script", h.task("A")["note"])
        self.assertFalse(h.store.one("SELECT 1 x FROM verifications WHERE task_id='A' AND verdict='PASSED'"))

    def test_changing_protected_files_needs_the_owner(self):
        h = self.project([agent("A", [".github/workflows/ci.yml"], ["a"])], {"a": command("README.md")})
        self.schedule(h, {"A": [{"writes": {".github/workflows/ci.yml": "on: push\n"}}]})
        self.assertEqual(h.states()["A"], "AWAITING_APPROVAL")
        self.assertEqual(h.store.one("SELECT operation FROM approvals WHERE status='pending'")["operation"],
                         "protected-change")

    def test_network_or_credential_commands_need_explicit_authorization(self):
        cmds = {"net": {**command("README.md"), "network": True}}
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["net"]}], cmds)
        result = h.run_checks(["net"], {"main": self.root})[0]
        self.assertEqual(result["status"], "SKIPPED")
        self.assertIn("run-command", result["record"]["reason"])
        h2 = self.project_again(cmds, {"approvals": {"preauthorized": [{"operation": "run-command",
                                                                         "target": "net"}]}})
        self.assertEqual(h2.run_checks(["net"], {"main": self.root})[0]["status"], "PASSED")

    def project_again(self, cmds, config):
        self.write_config([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": list(cmds)}], cmds, config=config)
        h = self.open()
        h.trust(OWNER)
        return h

    @unittest.skipUnless(netns_prefix(), "no network namespace support on this machine")
    def test_network_false_is_enforced_where_the_kernel_allows(self):
        server = socket.socket()
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        self.addCleanup(server.close)
        port = server.getsockname()[1]
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["c"]}],
                         {"c": {"argv": ["{python}", "connect.py", str(port)]}}, files={"connect.py": CONNECT})
        result = h.run_checks(["c"], {"main": self.root}, reuse=False)[0]
        self.assertEqual(result["status"], "PASSED", h.executor.excerpt(result))
        self.assertTrue(result["record"]["network_enforced"])

    @unittest.skipUnless(netns_prefix(), "no network namespace support on this machine")
    def test_isolated_commands_still_have_a_private_loopback(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["l"]}],
                         {"l": {"argv": ["{python}", "loop.py"]}}, files={"loop.py": LOOPBACK})
        result = h.run_checks(["l"], {"main": self.root}, reuse=False)[0]
        self.assertEqual(result["status"], "PASSED", h.executor.excerpt(result))


class PublishingIsolation(Case):
    """SEC-03: neither a manifest command nor an agent process launched by the harness can push."""

    def remote(self):
        bare = self.tmp / "remote.git"
        # Seeded by cloning, not pushing: this suite also runs as a harness command, where pushing is blocked.
        gitops.git(self.tmp, "clone", "-q", "--bare", str(self.root), str(bare))
        gitops.git(self.root, "remote", "add", "origin", str(bare))
        return bare, gitops.rev(bare, "refs/heads/main")

    def test_a_command_cannot_push_to_any_branch(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["p"]}],
                         {"p": {"argv": ["{python}", "push.py"]}}, files={"push.py": PUSH})
        bare, before = self.remote()
        gitops.git(self.root, *gitops.IDENTITY, "commit", "-q", "--allow-empty", "-m", "local only")
        result = h.run_checks(["p"], {"main": self.root}, reuse=False)[0]
        self.assertEqual(result["status"], "PASSED", h.executor.excerpt(result))
        self.assertEqual(gitops.rev(bare, "refs/heads/main"), before)
        self.assertNotEqual(gitops.git(bare, "rev-parse", "--verify", "-q", "refs/heads/agent-branch",
                                       check=False).returncode, 0)

    def test_an_agent_process_is_started_without_push_or_credentials_and_its_log_is_redacted(self):
        h = self.project([agent("A", ["a.txt"], ["a"])], {"a": command("a.txt")},
                         files={"agent.py": PUSH + "\n", "leak.py": LEAK})
        bare, before = self.remote()
        claim = h.claim("A", "fake-cli-1")
        packet = context.build(h, "A")
        os.environ["DEMO_TOKEN"] = "s3cr3t-value-123456"
        try:
            for script in ("agent.py", "leak.py"):
                adapter = ProcessAdapter("fake", {"argv": [sys.executable, str(self.root / script)],
                                                  "env_passthrough": ["DEMO_TOKEN"]})
                session = adapter.submit(h, claim, packet)["session_id"]
                deadline = time.monotonic() + 60
                while adapter.status(session) == "running":
                    self.assertLess(time.monotonic(), deadline)
                    time.sleep(0.1)
                log = next((h.project.dir / "runs").glob("agent-A-*.log")).read_text()
                if script == "agent.py":
                    self.assertIn("push refused", log)
                else:
                    self.assertNotIn("s3cr3t-value-123456", log)
                    self.assertNotIn("ghp_" + "A" * 36, log)
                    self.assertIn("[REDACTED]", log)
        finally:
            del os.environ["DEMO_TOKEN"]
        self.assertEqual(gitops.rev(bare, "refs/heads/main"), before)


class SigningIsolation(Case):
    def test_a_command_cannot_sign_with_the_owners_key(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["s"]}],
                         {"s": {"argv": ["{python}", "sign.py"]}}, files={"sign.py": SIGN})
        result = h.run_checks(["s"], {"main": self.root}, reuse=False)[0]
        self.assertEqual(result["status"], "PASSED", h.executor.excerpt(result))


class Secrets(Case):
    """SEC-05: synthetic secrets never reach logs, stored handoffs or exports."""

    def test_command_logs_handoffs_and_exports_are_redacted(self):
        h = self.project([agent("A", ["a.txt"], ["a"])],
                         {"a": command("a.txt"), "leak": {"argv": ["{python}", "leak.py"],
                                                          "env_passthrough": ["DEMO_TOKEN"]}},
                         files={"leak.py": LEAK})
        os.environ["DEMO_TOKEN"] = "s3cr3t-value-123456"
        try:
            run = h.run_checks(["leak"], {"main": self.root}, reuse=False)[0]
        finally:
            del os.environ["DEMO_TOKEN"]
        out = (h.project.dir / run["record"]["stdout"]["path"]).read_text()
        self.assertNotIn("s3cr3t-value-123456", out)
        self.assertNotIn("ghp_" + "A" * 36, out)
        body = self.implement(h, "A", "agent-1", {"a.txt": "a\n"}, submit=False)
        body["known_limitations"] = ["token=ghp_" + "B" * 36]
        h.submit(body)
        stored = h.store.one("SELECT body FROM handoffs WHERE task_id='A'")["body"]
        self.assertNotIn("B" * 36, stored)
        from harness import report
        self.assertNotIn("B" * 36, json.dumps(report.export(h)))


class HostedGate(Case):
    """SEC-06: required hosted checks gate release; every incomplete answer fails closed."""
    SHA = "a" * 40

    def run_(self, name, conclusion="success", status="completed", sha=None, rid=1):
        return {"name": name, "status": status, "conclusion": conclusion, "head_sha": sha or self.SHA, "id": rid}

    def test_every_incomplete_answer_blocks(self):
        req = ["test (ubuntu-latest)", "test (windows-latest)"]
        ok = [self.run_(req[0]), self.run_(req[1], rid=2)]
        verdict, reasons, _ = hosted_ci.evaluate(self.SHA, req, {"check_runs": ok, "statuses": [],
                                                                "required_by_rules": None})
        self.assertEqual(verdict, hosted_ci.ELIGIBLE, reasons)
        cases = {"missing": ok[:1], "skipped": [ok[0], self.run_(req[1], "skipped", rid=2)],
                 "cancelled": [ok[0], self.run_(req[1], "cancelled", rid=2)],
                 "failure": [ok[0], self.run_(req[1], "failure", rid=2)],
                 "neutral": [ok[0], self.run_(req[1], "neutral", rid=2)],
                 "pending": [ok[0], self.run_(req[1], None, "in_progress", rid=2)],
                 "other sha": [ok[0], self.run_(req[1], sha="b" * 40, rid=2)]}
        for label, runs in cases.items():
            with self.subTest(label):
                verdict, reasons, _ = hosted_ci.evaluate(self.SHA, req, {"check_runs": runs, "statuses": []})
                self.assertEqual(verdict, hosted_ci.BLOCKED)
                self.assertTrue(reasons)
        self.assertEqual(hosted_ci.evaluate(self.SHA, req, {"check_runs": ok}, require_rules=True)[0],
                         hosted_ci.BLOCKED, "unknown ruleset")
        more = hosted_ci.evaluate(self.SHA, req, {"check_runs": ok, "required_by_rules": ["lint"]})
        self.assertEqual(more[0], hosted_ci.BLOCKED, "rules add a required check that is missing")
        self.assertEqual(hosted_ci.evaluate(self.SHA, [], {"check_runs": ok})[0], hosted_ci.BLOCKED)

    def test_release_task_waits_for_hosted_checks_on_its_exact_commit(self):
        snapshot = self.tmp / "hosted.json"
        snapshot.write_text("{}")
        h = self.project([{**agent("A", ["a.txt"], ["a"]), "tier": 4}], {"a": command("a.txt")},
                         config={"ci": {"required_hosted_checks": ["test"], "poll_seconds": 0,
                                        "hosted_source": {"type": "file", "path": str(snapshot)}}})
        self.schedule(h)
        self.assertEqual(h.states()["A"], "VERIFIED")
        self.assertIn("waiting for required hosted checks", h.task("A")["note"])
        head = h.task("A")["head_sha"]
        snapshot.write_text(json.dumps({head: {"check_runs": [{"name": "test", "status": "completed",
                                                               "conclusion": "skipped", "head_sha": head}]}}))
        h.reconcile()
        self.assertEqual(h.states()["A"], "VERIFIED", "skipped is not success")
        snapshot.write_text(json.dumps({head: {"check_runs": [{"name": "test", "status": "completed",
                                                               "conclusion": "success", "head_sha": head}]}}))
        h.reconcile()
        self.assertEqual(h.states()["A"], "COMPLETED")
        self.assertEqual(h.store.one("SELECT verdict FROM release_checks ORDER BY id DESC LIMIT 1")["verdict"],
                         hosted_ci.ELIGIBLE)

    def test_unreachable_source_blocks(self):
        h = self.project([{**agent("A", ["a.txt"], ["a"]), "tier": 4}], {"a": command("a.txt")},
                         config={"ci": {"required_hosted_checks": ["test"],
                                        "hosted_source": {"type": "github", "repository": "o/r",
                                                          "api": "http://127.0.0.1:9"}}})
        result = hosted_ci.gate(h, self.SHA)
        self.assertEqual(result["verdict"], hosted_ci.BLOCKED)
        self.assertIn("unavailable", result["reasons"][0])
