"""Owner authorization (remediation SEC-04, SEC-02).

The owner holds a signing key that is stored only in encrypted form and unlocked by a passphrase typed at
a terminal. Trust of the configuration, every approval decision and every exceptional owner transition is
signed over an exact payload (operation, scope, target, checkpoint, expiry, project, trust hash). The
harness verifies signatures with the public key, so automatic acceptance needs no secret, while an agent
process that lacks the passphrase cannot produce a valid decision even if it deletes HARNESS_AGENT_ID or
calls the library directly.

Primitive: RSA with a full-domain SHA-256 hash (RSA-FDH), implemented with the standard library because
the project allows no third-party dependencies. Private key at rest: PBKDF2-HMAC-SHA256 (600k iterations)
derives an encryption key and a MAC key; HMAC-SHA256 in counter mode is the keystream and the ciphertext
is authenticated (encrypt-then-MAC). This construction has NOT been independently reviewed by a
cryptographer; see docs/SECURITY_MODEL.md for what it does and does not protect against.
"""
import getpass
import hashlib
import hmac
import json
import os
import secrets
from pathlib import Path

from .util import HarnessError, Refused, canonical, interactive_terminal, iso

KDF_ITERATIONS = 600_000
DEFAULT_BITS = 3072
MIN_BITS = 1024  # tests use small keys for speed; production keys are created with DEFAULT_BITS
SMALL_PRIMES = [p for p in range(3, 2000, 2) if all(p % d for d in range(3, int(p ** 0.5) + 1, 2))]


def _is_probable_prime(n, rounds=40):
    if n < 2:
        return False
    for p in SMALL_PRIMES:
        if n % p == 0:
            return n == p
    d, r = n - 1, 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for _ in range(rounds):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(r - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def _prime(bits):
    while True:
        candidate = secrets.randbits(bits) | (3 << (bits - 2)) | 1
        if _is_probable_prime(candidate):
            return candidate


def _fdh(message: bytes, n: int) -> int:
    """Full-domain hash: SHA-256 in counter mode stretched to the modulus size, reduced mod n."""
    size = (n.bit_length() + 7) // 8
    out, counter = b"", 0
    while len(out) < size:
        out += hashlib.sha256(b"harness-fdh" + counter.to_bytes(4, "big") + message).digest()
        counter += 1
    return int.from_bytes(out[:size], "big") % n


def fingerprint(public):
    return hashlib.sha256(canonical({"n": str(public["n"]), "e": public["e"]}).encode()).hexdigest()[:32]


def public_from_json(data):
    pub = {"n": int(data["n"]), "e": int(data["e"])}
    if pub["n"].bit_length() < MIN_BITS or pub["e"] < 3:
        raise Refused("owner public key is too weak")
    return pub


def verify(public, payload, signature) -> bool:
    try:
        sig = int(signature, 16)
    except (TypeError, ValueError):
        return False
    n, e = public["n"], public["e"]
    if not 0 < sig < n:
        return False
    return pow(sig, e, n) == _fdh(canonical(payload).encode(), n)


class Signer:
    """An unlocked owner key. Lives only in the memory of an owner-run process."""

    def __init__(self, private):
        self._k = private
        self.public = {"n": private["n"], "e": private["e"]}
        self.fingerprint = fingerprint(self.public)

    def sign(self, payload) -> str:
        k = self._k
        m = _fdh(canonical(payload).encode(), k["n"])
        # CRT
        s1, s2 = pow(m, k["dp"], k["p"]), pow(m, k["dq"], k["q"])
        h = (k["qinv"] * (s1 - s2)) % k["p"]
        sig = s2 + h * k["q"]
        assert pow(sig, k["e"], k["n"]) == m
        return format(sig, "x")


def generate(bits=DEFAULT_BITS):
    e = 65537
    while True:
        p, q = _prime(bits // 2), _prime(bits - bits // 2)
        if p == q:
            continue
        phi = (p - 1) * (q - 1)
        try:
            d = pow(e, -1, phi)
        except ValueError:
            continue
        return {"n": p * q, "e": e, "d": d, "p": p, "q": q, "dp": d % (p - 1), "dq": d % (q - 1),
                "qinv": pow(q, -1, p)}


def _keys(passphrase, salt, iterations):
    material = hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), salt, iterations, dklen=64)
    return material[:32], material[32:]


def _stream(key, nonce, length):
    out, counter = b"", 0
    while len(out) < length:
        out += hmac.new(key, nonce + counter.to_bytes(8, "big"), hashlib.sha256).digest()
        counter += 1
    return out[:length]


def seal(private, passphrase, iterations=KDF_ITERATIONS):
    if len(passphrase) < 8:
        raise Refused("the owner passphrase must have at least 8 characters")
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(16)
    enc, mac = _keys(passphrase, salt, iterations)
    plain = canonical({k: str(v) for k, v in private.items()}).encode()
    cipher = bytes(a ^ b for a, b in zip(plain, _stream(enc, nonce, len(plain))))
    tag = hmac.new(mac, salt + nonce + cipher, hashlib.sha256).hexdigest()
    pub = {"n": str(private["n"]), "e": private["e"]}
    return {"format": "master-harness-owner-key/1", "kdf": "pbkdf2-sha256", "iterations": iterations,
            "salt": salt.hex(), "nonce": nonce.hex(), "ciphertext": cipher.hex(), "tag": tag,
            "public": pub, "fingerprint": fingerprint({"n": private["n"], "e": private["e"]}), "created": iso()}


def unseal(sealed, passphrase) -> Signer:
    try:
        salt, nonce = bytes.fromhex(sealed["salt"]), bytes.fromhex(sealed["nonce"])
        cipher = bytes.fromhex(sealed["ciphertext"])
        enc, mac = _keys(passphrase, salt, int(sealed["iterations"]))
    except (KeyError, ValueError) as e:
        raise Refused(f"owner key file is malformed: {e}")
    expected = hmac.new(mac, salt + nonce + cipher, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sealed.get("tag", "")):
        raise Refused("wrong owner passphrase (or the key file was altered)")
    plain = bytes(a ^ b for a, b in zip(cipher, _stream(enc, nonce, len(cipher))))
    return Signer({k: int(v) for k, v in json.loads(plain).items()})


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


def create_key_file(passphrase, bits=DEFAULT_BITS, path=None, iterations=KDF_ITERATIONS):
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


def unlock_interactive(prompt="Owner passphrase: ", path=None) -> Signer:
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
    return unseal(sealed, passphrase)


def require_signer(signer, what):
    if not isinstance(signer, Signer):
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
            self.store.set_meta("owner_public", {"n": str(signer.public["n"]), "e": signer.public["e"]})
            self.store.event("owner_bound", "owner", None, fingerprint=signer.fingerprint, proof=proof)

    def rebind(self, old, new, project_id):
        """Rotate keys: the outgoing key signs the incoming fingerprint."""
        current = self.public()
        if current and fingerprint(current) != old.fingerprint:
            raise Refused("the outgoing key is not the bound owner key")
        proof = old.sign({"kind": "rebind", "project": project_id, "to": new.fingerprint})
        self.store.set_meta("owner_public", {"n": str(new.public["n"]), "e": new.public["e"]})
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


__all__ = ["Signer", "OwnerRecord", "generate", "seal", "unseal", "verify", "fingerprint", "create_key_file",
           "load_sealed", "unlock_interactive", "require_signer", "approval_payload", "HarnessError"]
