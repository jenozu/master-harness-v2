# QA.01 evidence

Publication only; no tests rerun.


This was QA.01 only. General incremental-verification correctness and efficiency remain with QA.02. No full suite, hosted workflow, real provider, paid API, push, merge, repository setting change or implementation correction was performed. Disposable local repositories and tests were used. The inspected checkout remained clean.

The final commit changes documentation only relative to `e57fb8c5e09127203086eb1b87f9950712ca718a`. Compared with the original audited checkpoint, security-relevant changes include new `authz.py`, `verification.py`, `hosted_ci.py`, `netns_exec.py` and changes to core, executor, adapters, gitops, config, db, CLI and tests. The later incremental change mostly adds evidence-key explanations and metrics around verification; it preserves the evidence-key payload and does not repair the approval-completion path.

Preserved remote refs observed locally: main `1bfad70c6e06d21831828eb16520086f1c8f01d1`; Candidate B `abc5708e210d46f4e2c0fc438250599a5f137a9d`; independent audit `5bfe35365cee0b96719dbd1f6ed0c7f7a1f5e918`. Original reference commit `9d52e9cfe8e63e5de023cb5836416d11ef638414` was retrievable through GitHub. Its prior architectural review was reused; no new comprehensive reference audit was needed.

GitHub read-only checks confirmed run 52558490236 completed successfully and all six check-runs have the exact requested head SHA: changes; Ubuntu 3.12; Ubuntu 3.10; Windows 3.12; macOS 3.12; required. This is verified existing CI evidence, not locally executed platform testing. The claim of 139 tests per job was not separately checked against job logs.



Read the remediation README, reassessment instructions, finding matrix, specification compliance, independent-verification summary, decision register, limitations, security model, approval policy, Windows setup, evidence ledger, hosted provenance, original comparison and both independent verification reports. Inspected applicable implementation paths and relevant test definitions.

Reused the final reproduction outputs for approval lookup, old-configuration invalidation, script pinning, restore identity checks, redaction and Git/environment bypasses. These are recorded historical executions, not executions by this reassessor. They justify avoiding another broad adversarial round, but do not prove all gate paths correct. In particular, the approval lookup tests do not cover an approval expiring while another approval remains pending.

The recorded successful environment-reset push and local send-pack/pushurl routes remain valid evidence of residual capability. They were not repeated. Their historical scripts use disposable local repositories; no real remote push was attempted here.

## 4. Targeted verification executed

Environment: Linux, Python 3.12.16. Seven selected cases total; no complete module or full suite rerun.

Four existing regressions passed:

1. `test_recovery_security.Security.test_path_traversal_and_links_rejected`.
2. `test_adversarial_integrity.Evidence.test_a_rewritten_run_row_invalidates_acceptance`.
3. `test_verifier_round2.Round2.test_new1_a_branch_created_before_its_worktree_is_never_adopted`.
4. `test_verifier_round2.Round2.test_new4_a_run_in_another_checkout_is_never_reused_as_evidence`.

Three new disposable checks confirmed the incorrect behaviors described below. Their assertions deliberately match observed behavior; their unittest “OK” means a defect was reproduced, not that security passed. Scripts and raw output are in the accompanying evidence archive. They use a throwaway test owner key, never the user's owner key. The fixture's temporary repositories are deleted afterward.

Windows junction checks were not independently executed here. The existing test explicitly exercises a Windows junction on that platform; current green Windows CI is reused evidence. No Windows ACL inspection, malicious concurrent link-swap test, external account isolation trial or real provider trial was performed.


Reproduction scripts import tests/support.py from the audited checkout. Adjust the sys.path entry to that checkout before use. Output files preserve the original executions. No execution is part of this publication.
