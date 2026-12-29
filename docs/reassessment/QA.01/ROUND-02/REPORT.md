# QA.01 ROUND-02 — G3f bounded correction verification

**PASS against owner-approved restricted V2.0 scope. No final owner acceptance.**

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

# Evidence

Checkpoint: 46401cfe21fbf53d2bcc75d903c04f2a755a6937. Previous: f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc.

Independent execution: Linux, Python 3.12, cryptography 50.0.0. 22 selected regressions passed: four QA01 IM01Acceptance cases, all 11 test_owner_crypto cases, seven OwnerAuthorization cases. Three adapted original reproductions passed. Raw output and updated scripts in reproductions/. No full suite or hosted trigger.

Source inspection: diff of core.acceptance/finalize/_finish_approved/reconcile, hosted_ci.gate, authz, CLI rebind/init, db restore identity, pyproject and directly relevant tests. New authorization uses maintained library primitives; retained custom legacy decoding/signing exists only for migration. This is integration/functional verification, not cryptanalysis or a cryptographic assurance certification.

Read prior branch REPORT, FINDINGS, EVIDENCE, HANDOFF and reproduction scripts; reused unchanged original evidence rather than repeating the audit. Read final-corrections correction register, evidence, handoff, owner decisions and instructions. Read OWNER_KEY_MIGRATION, RELEASE_V2_0_RESTRICTIONS, APPROVAL_POLICY, SECURITY_MODEL release scope and ROADMAP.

Hosted run 52605962433 was checked once through GitHub: exact head 46401cfe21fbf53d2bcc75d903c04f2a755a6937, status queued, conclusion null. No polling or waiting. No cross-platform success is claimed for this checkpoint.

Not performed: real owner-key migration, Windows/macOS execution, ACL/OS-account isolation, real-provider trials, branch-protection reinspection, full suite. Prior branch-protection permission limitation remains. No application edits, implementation-branch writes, merge or final acceptance.

Scripts retain the original checkout import path; adjust sys.path to the implementation checkout before running. Existing reproduction assertions were inverted to require corrected behavior.

## Remaining release gates

No unresolved QA.01 code blocker was reproduced. Exact-SHA hosted CI is pending/unverified. Owner must migrate real keys, enforce applicable branch protection and low-risk credential policy, complete real-provider acceptance and grant final acceptance. QA01-03 remains mandatory deferred V2.1 work, not a resolved security boundary. Minor stale historical summaries in final-corrections (including statements that IM.06 was not implemented) are superseded by D.01 records and source; do not rely on those summaries. No unrelated review was opened.

## Coordinator handoff

Consume HANDOFF.json. QA.02 owns general evidence reuse and fingerprints; QA.03 owns orchestration and overall specification reconciliation. Original report and findings remain unchanged. Prior weighted security score 6.5/10 (13/20) is historical; this bounded round does not recompute the broad rubric or overall score.
