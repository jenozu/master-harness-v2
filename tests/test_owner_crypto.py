"""IM.06 / D.01: owner signing on the maintained `cryptography` library (Ed25519, key format 2)."""
import hashlib
import hmac
import json
import secrets
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import authz  # noqa: E402
from harness.util import Refused, canonical  # noqa: E402


def legacy_key_file(path, passphrase, bits=1024):
    """Build a format-1 file exactly as the retired implementation wrote it (stdlib RSA, HMAC stream)."""
    def prime(b):
        while True:
            c = secrets.randbits(b) | (3 << (b - 2)) | 1
            if all(pow(a, c - 1, c) == 1 for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)):
                return c
    while True:
        p, q = prime(bits // 2), prime(bits - bits // 2)
        try:
            d = pow(65537, -1, (p - 1) * (q - 1))
            break
        except ValueError:
            continue
    priv = {"n": p * q, "e": 65537, "d": d, "p": p, "q": q}
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(16)
    m = hashlib.pbkdf2_hmac("sha256", passphrase.encode(), salt, 1000, dklen=64)
    plain = canonical({k: str(v) for k, v in priv.items()}).encode()
    stream, i = b"", 0
    while len(stream) < len(plain):
        stream += hmac.new(m[:32], nonce + i.to_bytes(8, "big"), hashlib.sha256).digest(); i += 1
    cipher = bytes(a ^ b for a, b in zip(plain, stream))
    pub = {"n": str(priv["n"]), "e": 65537}
    Path(path).write_text(json.dumps({"format": authz.LEGACY_FORMAT, "kdf": "pbkdf2-sha256", "iterations": 1000,
        "salt": salt.hex(), "nonce": nonce.hex(), "ciphertext": cipher.hex(),
        "tag": hmac.new(m[32:], salt + nonce + cipher, hashlib.sha256).hexdigest(), "public": pub,
        "fingerprint": authz.fingerprint(pub), "created": "x"}))
    return pub


class Ed25519Signing(unittest.TestCase):
    def setUp(self):
        self.signer = authz.Signer(authz.generate())
        self.payload = authz.approval_payload("P", {"id": 1, "task_id": "T", "operation": "deploy", "scope": "s",
                                                    "target": "t", "checkpoint": "abc", "restrictions": "[]"},
                                              "approved", "2030-01-01T00:00:00Z", "trusthash")

    def test_uses_library_ed25519(self):
        from cryptography.hazmat.primitives.asymmetric import ed25519
        self.assertIsInstance(self.signer._k, ed25519.Ed25519PrivateKey)
        self.assertEqual(self.signer.public["alg"], "ed25519")
        self.assertEqual(len(bytes.fromhex(self.signer.sign(self.payload))), 64)

    def test_exact_payload_binding(self):
        sig = self.signer.sign(self.payload)
        self.assertTrue(authz.verify(self.signer.public, self.payload, sig))
        for field, value in [("checkpoint", "abd"), ("expires_at", "2031-01-01T00:00:00Z"), ("operation", "x"),
                             ("decision", "denied"), ("trust_hash", "other"), ("project", "Q")]:
            changed = dict(self.payload, **{field: value})
            self.assertFalse(authz.verify(self.signer.public, changed, sig), field)

    def test_wrong_key_and_garbage_rejected(self):
        other = authz.Signer(authz.generate())
        sig = self.signer.sign(self.payload)
        self.assertFalse(authz.verify(other.public, self.payload, sig))
        for bad in ["", "zz", "00" * 64, sig[:-2], None]:
            self.assertFalse(authz.verify(self.signer.public, self.payload, bad))

    def test_legacy_public_key_verifies_nothing(self):
        pub = authz.public_from_json({"n": str(2 ** 1100 + 1), "e": 65537})
        self.assertTrue(authz.is_legacy(pub))
        self.assertFalse(authz.verify(pub, self.payload, "01"))

    def test_malformed_public_record_refused(self):
        for bad in [{"alg": "ed25519", "key": "abc"}, {"alg": "ed25519"}, {}, "x"]:
            with self.assertRaises(Refused):
                authz.public_from_json(bad)


class KeyStorage(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def test_versioned_encrypted_file_round_trip(self):
        path = self.dir / "owner.key"
        sealed = authz.create_key_file("correct horse", path=path)
        raw = path.read_text()
        self.assertEqual(sealed["format"], "master-harness-owner-key/2")
        self.assertIn("ENCRYPTED PRIVATE KEY", raw)
        signer = authz.unseal(authz.load_sealed(path), "correct horse")
        self.assertEqual(signer.fingerprint, sealed["fingerprint"])
        with self.assertRaises(Refused):
            authz.unseal(authz.load_sealed(path), "wrong passphrase")
        with self.assertRaises(Refused):
            authz.create_key_file("correct horse", path=path)  # never overwritten
        if hasattr(__import__("os"), "getuid"):
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_short_passphrase_and_swapped_public_refused(self):
        with self.assertRaises(Refused):
            authz.create_key_file("short", path=self.dir / "a.key")
        sealed = authz.seal(authz.generate(), "long enough pass")
        sealed["fingerprint"] = authz.Signer(authz.generate()).fingerprint
        with self.assertRaises(Refused):
            authz.unseal(sealed, "long enough pass")

    def test_unknown_format_refused(self):
        with self.assertRaises(Refused):
            authz.unseal({"format": "master-harness-owner-key/9"}, "whatever pass")


class LegacyMigration(unittest.TestCase):
    """Format-1 keys can only hand a project to a format-2 key; they authorize nothing else."""

    def test_legacy_key_only_signs_handover(self):
        d = Path(tempfile.mkdtemp())
        legacy_key_file(d / "old.key", "old passphrase")
        old = authz.unseal(authz.load_sealed(d / "old.key"), "old passphrase")
        self.assertTrue(old.legacy)
        with self.assertRaises(Refused):
            old.sign({"kind": "approval"})
        with self.assertRaises(Refused):
            authz.require_signer(old, "decide approvals")
        self.assertTrue(old.sign({"kind": "rebind", "project": "P", "to": "f"}))
        with self.assertRaises(Refused):
            authz.unseal(authz.load_sealed(d / "old.key"), "wrong passphrase")

    def test_interactive_unlock_refuses_legacy_except_for_rebind(self):
        d = Path(tempfile.mkdtemp())
        legacy_key_file(d / "old.key", "old passphrase")
        with mock.patch.object(authz, "interactive_terminal", lambda: True), \
                mock.patch("getpass.getpass", lambda *_: "old passphrase"), \
                mock.patch.dict("os.environ", {}, clear=False) as env:
            env.pop("HARNESS_AGENT_ID", None)
            with self.assertRaises(Refused):
                authz.unlock_interactive(path=d / "old.key")
            self.assertTrue(authz.unlock_interactive(path=d / "old.key", allow_legacy=True).legacy)


sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import Case, command  # noqa: E402


class LegacyProjectHandover(Case):
    def test_legacy_bound_project_is_untrusted_until_handed_over(self):
        h = self.project([{"id": "S", "phase": "1", "type": "SCRIPT", "verify": ["a"]}], {"a": command("README.md")})
        d = Path(tempfile.mkdtemp())
        pub = legacy_key_file(d / "old.key", "old passphrase")
        old = authz.unseal(authz.load_sealed(d / "old.key"), "old passphrase")
        h.store.set_meta("owner_public", pub)  # a project bound under format 1
        self.assertFalse(h.trusted(), "format-1 signatures no longer authorize anything")
        new = authz.Signer(authz.generate())
        with self.assertRaises(Refused):
            h.owner.rebind(old, old, h.project.id)  # the incoming key must be format 2
        h.owner.rebind(old, new, h.project.id)
        h.trust(new)
        self.assertTrue(h.trusted())
        self.assertEqual(h.store.get_meta("owner_public"), new.public)
        self.assertTrue(h.store.one("SELECT 1 x FROM events WHERE kind='owner_rebound'"))


if __name__ == "__main__":
    unittest.main()
