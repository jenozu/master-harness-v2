# Finding dispositions

## QA01-01 — VERIFIED_RESOLVED

Shared acceptance/finalize predicate rechecks configured, protected and dynamic approvals. Expired approval is re-requested; final decision cannot skip it.

## QA01-02 — VERIFIED_RESOLVED

Hosted gate reapplied after final owner decision and reconciliation. Every cache verdict is bounded by poll_seconds. Failed/unknown/newly required checks block.

## QA01-03 — OWNER_APPROVED_DEFERRED

D.02 permits cooperative-only V2.0. SECURITY_MODEL and RELEASE_V2_0_RESTRICTIONS plus ROADMAP explicitly require V2.1 controller/worker separation. Isolation is not implemented or resolved.

## QA01-04 — VERIFIED_RESOLVED

D.01 exception in AGENTS and pyproject. New signing uses cryptography Ed25519 and encrypted PKCS#8. Exact canonical payload and protocol prefix retained. Legacy public keys authorize nothing; legacy unlock/signing only supports handover. Rotation changes bound key, invalidating obsolete trust/approvals; re-trust required.

## QA01-05 — VERIFIED_RESOLVED

APPROVAL_POLICY now says reason is shown, not signed; scope/restrictions are signed owner-facing conditions, not interpreted policy.
