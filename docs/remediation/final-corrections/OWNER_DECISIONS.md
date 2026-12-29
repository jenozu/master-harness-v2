# Owner decisions (Phase 2) — decided 2026-12-29

Nothing here was implemented: no cryptographic dependency was added, no OS account created, no system
security setting changed and no sandbox built.

## IM.06 — QA01-04: replace custom signing and key sealing

> **Decided (D.01, approved): option A, implemented.** The "Today" text below describes the code before the
> decision; see `docs/OWNER_KEY_MIGRATION.md`.

**Today:** `harness/authz.py` implements RSA-FDH signing, prime generation and passphrase sealing with the
standard library. It works and is tested, but has had no specialist review, so it gives no production
cryptographic assurance.

**Options**
| Option | What changes | Cost / risk |
|---|---|---|
| A. Narrow stdlib exception: the `cryptography` package for Ed25519 signing and its supported encrypted PKCS#8 key serialization (**recommended**) | `authz.Signer`/`verify`/`seal`/`unseal` call the library; key file format v2; `harness owner migrate-key` re-signs trust and the bound key with the old key's proof | One maintained dependency (compiled wheels for Windows/macOS/Linux, no Smart App Control issue via `python -m pip`); removes all custom crypto code |
| B. External signer: OpenSSH `ssh-keygen -Y sign/verify` with an `ssh-agent` or hardware key | Signing and verification shell out to an installed program; the harness never holds the private key | No Python dependency; relies on an external binary being present and pinned; hardware keys give the strongest protection against key theft |
| C. Keep the custom code, cooperative use only | Documentation only | No change; must not be described as protection against hostile agents |

**Implications common to A and B:** payload binding (`authz.approval_payload`, trust statement) stays exactly
as it is; a key-format version and a migration/rotation path are required; test-only small keys must be
rejected outside tests (add a minimum key-strength check to `verify` in production mode).

**Acceptance criteria:** no custom primitive remains in `authz.py`; trust and approvals made with the old
key are migrated by a signed rotation event or re-signed; signature round-trip, tamper, wrong-key, expiry
and migration tests pass on Windows, macOS and Linux hosted CI; the stdlib-only rule in `AGENTS.md` records
the exception (option A) or the external program requirement (option B).

## IM.07 — QA01-03: controller/worker isolation

> **Decided (D.02, approved):** V2.0 is a restricted release; isolation is the mandatory V2.1 milestone and is
> not implemented now. "Today" below still describes the current state. See `docs/RELEASE_V2_0_RESTRICTIONS.md`.

**Today:** workers (agents and check commands) run as the same OS user as the controller, so they can read or
write `state.db`, the owner key file, harness code, credentials and evidence. The security model already
disclaims this. **Until decided, any release is restricted to cooperative, trusted local workflows.**

**Options**
| Option | Boundary | Effort |
|---|---|---|
| A. Two local accounts (**recommended first step**): a controller account owning `.harness/`, the owner key and harness code; a worker account that can write only its worktree folder and an outbox; the controller launches workers as that account (`runas`/`CreateProcessWithLogonW` on Windows, `sudo -u`/`su` or a systemd user unit on POSIX) | OS file permissions and ACLs | Moderate: account creation, ACL scripts per OS, launcher changes, documented verification |
| B. Manually dispatched worker VM or container: the controller exports a packet and worktree; the worker environment returns a handoff bundle; the controller verifies in its own checkout | Machine boundary | Lower code change, more operational work per task |
| C. Cooperative only | none | Documentation only |

**Implications:** shared git metadata must not be writable by workers (worktrees share `.git`; option A
needs a separate clone or a bundle exchange per worker); verification checkouts must be controller-owned;
credential stores, SSH agents and sockets must be unreachable from the worker account; Windows profile ACL
inheritance has to be checked rather than assumed; `network: false` stays unenforced on Windows/macOS.

**Acceptance criteria (from QA01-03):** a demonstrated deployment in which a worker **cannot** read or write
controller state, owner keys, credentials, harness binaries or authoritative evidence, **can** edit its
assigned worktree and deliver its handoff, and no production credentials reach candidate-executing processes;
documented, repeatable verification steps for Windows (the owner's platform) and one POSIX platform; claims in
`SECURITY_MODEL.md` changed only after that demonstration.

## Decision record
| ID | Decision | Owner answer |
|---|---|---|
| IM.06 | D.01: A, the `cryptography` library, with a narrow exception to stdlib-only | **APPROVED**, implemented: Ed25519 plus encrypted PKCS#8, key format 2, format-1 handover only (`docs/OWNER_KEY_MIGRATION.md`, `tests/test_owner_crypto.py`) |
| IM.07 | D.02: restricted V2.0 release; hardened isolation is a mandatory V2.1 milestone | **APPROVED**, documentation only: `docs/RELEASE_V2_0_RESTRICTIONS.md`; isolation not implemented (by decision) |
| D.03 | Platform scope | **APPROVED** (2026-12-29): Windows and Linux mandatory for V2.0; macOS support and mandatory verification deferred to V2.1; no macOS compatibility claim. Recorded in `.github/workflows/test.yml`, `docs/RELEASE_V2_0_RESTRICTIONS.md`, `ROADMAP.md`, `SPEC_COMPLIANCE.md`. Branch protection settings not changed |
