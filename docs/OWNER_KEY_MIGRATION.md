# Owner key format 2 and migration (IM.06 / owner decision D.01)

## Key format 2 (current)
- **Signatures:** Ed25519 from the maintained `cryptography` package. It is the only authorized exception to
  the standard-library-only rule. Each signed message is `master-harness/sig/2\0` plus the canonical JSON
  payload, so a signature can't be reused for a different payload or protocol version.
- **Private key at rest:** PKCS#8 PEM, encrypted with the owner passphrase using the library's
  `BestAvailableEncryption`. The file is `{"format": "master-harness-owner-key/2", "alg": "ed25519", ...}`,
  created with mode 0600 and never overwritten. On unlock, the key's fingerprint must match the file's recorded
  fingerprint.
- **Project record:** `owner_public = {"alg": "ed25519", "key": <32-byte hex>}`.
- **Unchanged semantics:** approvals are still bound to project, approval id, task, operation, scope, target,
  exact checkpoint, restrictions, decision, expiry and trust hash. Expiry and re-checking happen in the single
  acceptance predicate (IM.01). The passphrase is read only from the terminal. Agent sessions are refused.

## Format 1 (retired)
Format 1 used stdlib RSA-FDH with a hand-written stream cipher. Its signatures **no longer authorize
anything**: a project still bound to a format-1 key reports itself as untrusted, and its approvals don't
count. A format-1 file can be unlocked for exactly one purpose: signing the handover of a project to a
format-2 key. The harness refuses any other use, both at the terminal and in the library.

## Migration or rotation (the owner runs this in their own terminal)
1. `python -m pip install "cryptography>=42"`
2. Move the old file aside, for example `owner.key` to `owner-v1.key`. Keep it until every project has been
   handed over.
3. `harness owner init` creates the new format-2 key at the default location. `--key-file PATH` writes it
   somewhere else.
4. In each project, run `harness owner rebind --old-key PATH/owner-v1.key`. It unlocks the old key (format 1 is
   allowed here only), then the new key. The old key signs the handover, which is recorded as the
   `owner_rebound` event. The project is then re-trusted under the new key.
5. Run `harness owner show` and `harness status`, and confirm the new fingerprint and `trusted`.
6. Pending approvals that were signed with the old key must be decided again. Archive or delete the old
   file once every project has been handed over.

Rotating from one format-2 key to another uses the same `rebind` procedure. Backups still restore only into
the project and owner key they belong to. The comparison is by fingerprint, so it works for both formats.

Tests: `tests/test_owner_crypto.py` and `test_adversarial_security.OwnerAuthorization`.
