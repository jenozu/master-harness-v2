# Evidence

Checkpoint: 46401cfe21fbf53d2bcc75d903c04f2a755a6937. Previous: f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc.

Independent execution: Linux, Python 3.12, cryptography 50.0.0. 22 selected regressions passed: four QA01 IM01Acceptance cases, all 11 test_owner_crypto cases, seven OwnerAuthorization cases. Three adapted original reproductions passed. Raw output and updated scripts in reproductions/. No full suite or hosted trigger.

Source inspection: diff of core.acceptance/finalize/_finish_approved/reconcile, hosted_ci.gate, authz, CLI rebind/init, db restore identity, pyproject and directly relevant tests. New authorization uses maintained library primitives; retained custom legacy decoding/signing exists only for migration. This is integration/functional verification, not cryptanalysis or a cryptographic assurance certification.

Read prior branch REPORT, FINDINGS, EVIDENCE, HANDOFF and reproduction scripts; reused unchanged original evidence rather than repeating the audit. Read final-corrections correction register, evidence, handoff, owner decisions and instructions. Read OWNER_KEY_MIGRATION, RELEASE_V2_0_RESTRICTIONS, APPROVAL_POLICY, SECURITY_MODEL release scope and ROADMAP.

Hosted run 52605962433 was checked once through GitHub: exact head 46401cfe21fbf53d2bcc75d903c04f2a755a6937, status queued, conclusion null. No polling or waiting. No cross-platform success is claimed for this checkpoint.

Not performed: real owner-key migration, Windows/macOS execution, ACL/OS-account isolation, real-provider trials, branch-protection reinspection, full suite. Prior branch-protection permission limitation remains. No application edits, implementation-branch writes, merge or final acceptance.

Scripts retain the original checkout import path; adjust sys.path to the implementation checkout before running. Existing reproduction assertions were inverted to require corrected behavior.
