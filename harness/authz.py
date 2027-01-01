"""Owner authorization (remediation SEC-04, SEC-02; owner decision D.01 / IM.06).

The owner holds a signing key that is stored only in encrypted form and unlocked by a passphrase typed at
a terminal. Trust of the configuration, every approval decision and every exceptional owner transition is
signed over an exact payload (operation, scope, target, checkpoint, expiry, project, trust hash). The
harness verifies signatures with the public key, so automatic acceptance needs no secret, while an agent
process that lacks the passphrase cannot produce a valid decision even if it deletes HARNESS_AGENT_ID or
calls the library directly.

Primitives (key format 2): Ed25519 signatures and passphrase-encrypted PKCS#8 storage, both from the
maintained `cryptography` library (the one authorized exception to the standard-library-only rule).

Key format 1 (stdlib RSA-FDH, hand-written stream cipher) is LEGACY. Its signatures are no longer accepted
for any authorization. A format-1 key file can still be unlocked for exactly one purpose: signing the
handover of a project to a format-2 key (`harness owner rebind`). See docs/OWNER_KEY_MIGRATION.md.
"""
import getpass
import hashlib
import hmac
import json
import os
from pathlib import Path

from .util import HarnessError, Refused, canonical, interactive_terminal, iso

KEY_FORMAT = "master-harness-owner-key/2"
LEGACY_FORMAT = "master-harness-owner-key/1"
ALG = "ed25519"
MIN_PASSPHRASE = 8


def _crypto():
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ed25519
        from cryptography.exceptions import InvalidSignature
    except ImportError:  # pragma: no cover - exercised only on a broken install
        raise HarnessError("owner signing needs the `cryptography` package: python -m pip install cryptography")
    return serialization, ed25519, InvalidSignature


def _message(payload) -> bytes:
    return b"master-harness/sig/2\0" + canonical(payload).encode()


def fingerprint(public):
    """Fingerprint of a public record. Legacy RSA records keep their format-1 fingerprint."""
    if public.get("alg") == ALG:
        return hashlib.sha256(canonical({"alg": ALG, "key": public["key"]}).encode()).hexdigest()[:32]
    return hashlib.sha256(canonical({"n": str(public["n"]), "e": public["e"]}).encode()).hexdigest()[:32]


def public_from_json(data):
    """Normalise a stored public record. A legacy RSA record is returned marked legacy; it verifies nothing."""
    if not isinstance(data, dict):
        raise Refused("owner public key record is malformed")
    if data.get("alg") == ALG:
        key = str(data.get("key", ""))
        try:
            raw = bytes.fromhex(key)
        except ValueError:
            raw = b""
        if len(raw) != 32:
            raise Refused("owner public key record is malformed")
        return {"alg": ALG, "key": key.lower()}
    if "n" in data and "e" in data:
        return {"alg": "legacy-rsa-fdh", "n": int(data["n"]), "e": int(data["e"])}
    raise Refused("owner public key record is malformed")


def is_legacy(public):
    return public.get("alg") != ALG


def verify(public, payload, signature) -> bool:
    """True only for a valid Ed25519 signature over this exact payload. Legacy keys verify nothing."""
    if not public or is_legacy(public) or not isinstance(signature, str):
        return False
    serialization, ed25519, InvalidSignature = _crypto()
    try:
        key = ed25519.Ed25519PublicKey.from_public_bytes(bytes.fromhex(public["key"]))
        key.verify(bytes.fromhex(signature), _message(payload))
        return True
    except (ValueError, InvalidSignature):
        return False


class Signer:
    """An unlocked format-2 owner key. Lives only in the memory of an owner-run process."""

    legacy = False

    def __init__(self, private):
        serialization, ed25519, _ = _crypto()
        if not isinstance(private, ed25519.Ed25519PrivateKey):
            raise Refused("an owner signer needs an Ed25519 private key")
        self._k = private
        raw = private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        self.public = {"alg": ALG, "key": raw.hex()}
        self.fingerprint = fingerprint(self.public)

    def sign(self, payload) -> str:
        return self._k.sign(_message(payload)).hex()


class LegacySigner:
    """An unlocked format-1 key. It can only sign the handover of a project to a format-2 key."""

    legacy = True

    def __init__(self, private):
        self._k = private
        self.public = {"alg": "legacy-rsa-fdh", "n": private["n"], "e": private["e"]}
        self.fingerprint = fingerprint(self.public)

    def sign(self, payload) -> str:
        if not (isinstance(payload, dict) and payload.get("kind") == "rebind"):
            raise Refused("a legacy (format 1) owner key may only hand a project over to a new key; "
                          "see docs/OWNER_KEY_MIGRATION.md")
        k, size = self._k, (self._k["n"].bit_length() + 7) // 8
        out, counter = b"", 0
        while len(out) < size:
            out += hashlib.sha256(b"harness-fdh" + counter.to_bytes(4, "big") + canonical(payload).encode()).digest()
            counter += 1
        m = int.from_bytes(out[:size], "big") % k["n"]
        return format(pow(m, k["d"], k["n"]), "x")


def generate(bits=None):
    """A new Ed25519 private key. `bits` is accepted for call compatibility and ignored."""
    _, ed25519, _ = _crypto()
    return ed25519.Ed25519PrivateKey.generate()


def seal(private, passphrase, iterations=None):
    """Encrypt a key for storage. `iterations` is ignored: the library chooses its KDF parameters."""
    if len(passphrase) < MIN_PASSPHRASE:
        raise Refused(f"the owner passphrase must have at least {MIN_PASSPHRASE} characters")
    serialization, _, _ = _crypto()
    pem = private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                serialization.BestAvailableEncryption(passphrase.encode("utf-8")))
    signer = Signer(private)
    return {"format": KEY_FORMAT, "alg": ALG, "private_pkcs8_pem": pem.decode("ascii"),
            "public": signer.public, "fingerprint": signer.fingerprint, "created": iso()}


def _legacy_unseal(sealed, passphrase):
    try:
        salt, nonce = bytes.fromhex(sealed["salt"]), bytes.fromhex(sealed["nonce"])
        cipher = bytes.fromhex(sealed["ciphertext"])
        material = hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), salt, int(sealed["iterations"]),
                                       dklen=64)
    except (KeyError, ValueError) as e:
        raise Refused(f"owner key file is malformed: {e}")
    enc, mac = material[:32], material[32:]
    if not hmac.compare_digest(hmac.new(mac, salt + nonce + cipher, hashlib.sha256).hexdigest(),
                               sealed.get("tag", "")):
        raise Refused("wrong owner passphrase (or the key file was altered)")
    stream, counter = b"", 0
    while len(stream) < len(cipher):
        stream += hmac.new(enc, nonce + counter.to_bytes(8, "big"), hashlib.sha256).digest()
        counter += 1
    plain = bytes(a ^ b for a, b in zip(cipher, stream))
    return LegacySigner({k: int(v) for k, v in json.loads(plain).items()})


def unseal(sealed, passphrase):
    """Unlock a key file: a Signer for format 2, a LegacySigner (handover only) for format 1."""
    fmt = sealed.get("format") if isinstance(sealed, dict) else None
    if fmt == LEGACY_FORMAT:
        return _legacy_unseal(sealed, passphrase)
    if fmt != KEY_FORMAT or sealed.get("alg") != ALG:
        raise Refused(f"unsupported owner key format {fmt!r}")
    serialization, _, _ = _crypto()
    try:
        private = serialization.load_pem_private_key(sealed["private_pkcs8_pem"].encode("ascii"),
                                                     passphrase.encode("utf-8"))
    except (KeyError, TypeError, ValueError):
        raise Refused("wrong owner passphrase (or the key file was altered)")
    signer = Signer(private)
    if signer.fingerprint != sealed.get("fingerprint"):
        raise Refused("owner key file is inconsistent: its fingerprint does not match its key")
    return signer


# ---------- key location and terminal unlock ----------

def key_dir():
    override = os.environ.get("HARNESS_OWNER_HOME")
    if override:
        return Path(override)
    if os.name == "nt":
        return Path(os.environ.get("APPDATA", Path.home())) / "master-harness"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "master-harness"


def key_path():
    return key_dir() / "owner.key"


def create_key_file(passphrase, bits=None, path=None, iterations=None):
    path = Path(path or key_path())
    if path.exists():
        raise Refused(f"{path} already exists; not overwritten")
    sealed = seal(generate(bits), passphrase, iterations)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(sealed, f, indent=2)
    return sealed


def load_sealed(path=None):
    path = Path(path or key_path())
    if not path.is_file():
        raise Refused(f"no owner key at {path}; the owner runs `harness owner init` once")
    return json.loads(path.read_text(encoding="utf-8"))


def unlock_interactive(prompt="Owner passphrase: ", path=None, allow_legacy=False):
    """Read the passphrase from the controlling terminal only (never from an environment variable,
    argument or pipe), so an unattended agent process cannot answer it."""
    if os.environ.get("HARNESS_AGENT_ID"):
        raise Refused("an agent session may not act as the owner")
    if not interactive_terminal():
        raise Refused("this is an owner decision: run it yourself in an interactive terminal")
    sealed = load_sealed(path)
    try:
        passphrase = getpass.getpass(prompt)
    except (EOFError, KeyboardInterrupt, OSError):
        raise Refused("this is an owner decision: run it yourself in an interactive terminal")
    signer = unseal(sealed, passphrase)
    if signer.legacy and not allow_legacy:
        raise Refused("this owner key uses the retired format 1; create a new key with `harness owner init "
                      "--key-file NEW` and hand each project over with `harness owner rebind` "
                      "(docs/OWNER_KEY_MIGRATION.md)")
    return signer


def require_signer(signer, what):
    if not isinstance(signer, Signer):  # LegacySigner is deliberately not accepted
        raise Refused(f"only the owner may {what}: an unlocked owner key is required")
    return signer


class OwnerRecord:
    """The project's bound owner public key (trust-on-first-use, recorded in the event chain)."""

    def __init__(self, store):
        self.store = store

    def public(self):
        data = self.store.get_meta("owner_public")
        return public_from_json(data) if data else None

    def bind(self, signer, project_id):
        current = self.public()
        if current and fingerprint(current) != signer.fingerprint:
            raise Refused(f"this project is bound to owner key {fingerprint(current)}; "
                          f"the unlocked key is {signer.fingerprint}. Use `harness owner rebind`.")
        if not current:
            proof = signer.sign({"kind": "bind", "project": project_id, "fingerprint": signer.fingerprint})
            if is_legacy(signer.public):
                raise Refused("a legacy owner key cannot be bound to a project")
            self.store.set_meta("owner_public", signer.public)
            self.store.event("owner_bound", "owner", None, fingerprint=signer.fingerprint, proof=proof)

    def rebind(self, old, new, project_id):
        """Rotate keys: the outgoing key signs the incoming fingerprint."""
        require_signer(new, "receive a project (the incoming key must be format 2)")
        current = self.public()
        if current and fingerprint(current) != old.fingerprint:
            raise Refused("the outgoing key is not the bound owner key")
        proof = old.sign({"kind": "rebind", "project": project_id, "to": new.fingerprint})
        self.store.set_meta("owner_public", new.public)
        self.store.event("owner_rebound", "owner", None, frm=old.fingerprint, to=new.fingerprint, proof=proof)

    def verify(self, payload, signature):
        pub = self.public()
        return bool(pub) and verify(pub, payload, signature)

    def fingerprint(self):
        pub = self.public()
        return fingerprint(pub) if pub else ""


def approval_payload(project_id, row, decision, expires_at, trust_hash):
    """The exact statement an owner signs for one approval decision."""
    return {"kind": "approval", "project": project_id, "approval_id": row["id"], "task_id": row["task_id"],
            "operation": row["operation"], "scope": row["scope"], "target": row["target"],
            "checkpoint": row["checkpoint"], "restrictions": row["restrictions"], "decision": decision,
            "expires_at": expires_at, "trust_hash": trust_hash}


__all__ = ["Signer", "LegacySigner", "is_legacy", "OwnerRecord", "generate", "seal", "unseal", "verify", "fingerprint", "create_key_file",
           "load_sealed", "unlock_interactive", "require_signer", "approval_payload", "HarnessError"]
