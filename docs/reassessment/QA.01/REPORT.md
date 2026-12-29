# QA.01 — Security & Authorization: targeted reassessment

**Verdict: REVISE. Owner acceptance is not granted.**

Date: 2026-12-29, America/Toronto. Repository: jenozu/master-harness-v2. Exact inspected checkpoint: `f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc`, matching `origin/build/v2` and draft, open, unmerged PR #1 when checked. Original audited checkpoint: `dc43d5e3ab86180b0f76a286b488c582b448ff4d`.

The remediation materially improves accidental-misuse protection, authorization records, verification provenance and credential hygiene. It does not yet satisfy release security: the final owner-approval completion path skips required gate checks. Two reproductions confirm completion with an expired required approval and completion after a fresh hosted gate reports BLOCKED. A third check confirms successful hosted results are cached without an age limit.

## 1. Scope and provenance

This was QA.01 only. General incremental-verification correctness and efficiency remain with QA.02. No full suite, hosted workflow, real provider, paid API, push, merge, repository setting change or implementation correction was performed. Disposable local repositories and tests were used. The inspected checkout remained clean.

The final commit changes documentation only relative to `e57fb8c5e09127203086eb1b87f9950712ca718a`. Compared with the original audited checkpoint, security-relevant changes include new `authz.py`, `verification.py`, `hosted_ci.py`, `netns_exec.py` and changes to core, executor, adapters, gitops, config, db, CLI and tests. The later incremental change mostly adds evidence-key explanations and metrics around verification; it preserves the evidence-key payload and does not repair the approval-completion path.

Preserved remote refs observed locally: main `1bfad70c6e06d21831828eb16520086f1c8f01d1`; Candidate B `abc5708e210d46f4e2c0fc438250599a5f137a9d`; independent audit `5bfe35365cee0b96719dbd1f6ed0c7f7a1f5e918`. Original reference commit `9d52e9cfe8e63e5de023cb5836416d11ef638414` was retrievable through GitHub. Its prior architectural review was reused; no new comprehensive reference audit was needed.

GitHub read-only checks confirmed run 52558490236 completed successfully and all six check-runs have the exact requested head SHA: changes; Ubuntu 3.12; Ubuntu 3.10; Windows 3.12; macOS 3.12; required. This is verified existing CI evidence, not locally executed platform testing. The claim of 139 tests per job was not separately checked against job logs.

## 2. Original findings and current disposition

| Original finding | Current security disposition | Evidence class |
|---|---|---|
| SEC-01 unrestricted completion (B) | B-only original defect; A owner-only transitions now require a Signer, but final approval completion has QA01-01 below | Inspected source; reused original comparison |
| SEC-02 caller Boolean command approval (B); A unsigned trust hash | A now signs configuration, command definitions, resolved executable paths and entry-file hashes. This is a meaningful correction within the trusted-control-process model | Inspected source; reused approval adversarial evidence |
| SEC-03 capability metadata without OS boundary | Partial. Reduced environment, inherited Git configuration restrictions and optional Linux network namespaces improve hygiene. Same-identity hostile-process containment remains absent | Inspected source; reused confirmed residual reproductions |
| SEC-04 unauthenticated human identity | Partial. Signed exact-payload decisions replace approver names. Authorization lookup checks expiry and current configuration, but completion does not consistently use it | Inspected source; independently executed QA01-01 |
| SEC-05 adapter secrets in logs | Substantially corrected for known values/patterns. Adapter logs and persisted objects use redaction; split/transformed secrets remain outside the guarantee | Inspected source; reused final D8 outputs |
| SEC-06 hosted checks not gating release | Partial. Exact-SHA fail-closed evaluation exists, but approval completion and unlimited success caching leave QA01-02 open. An unconfigured hosted gate still permits local-only release | Inspected source; independently executed QA01-02 |
| SEC-07 candidate weakening verification script | Substantially corrected for pinned entry files and protected paths. Imported candidate code is deliberately not all pinned; this is not an OS sandbox or proof that candidate-written tests are honest | Inspected source; reused final D3/D4 evidence |
| COR-01 exact checkpoint / COR-07 evidence integrity | Fresh detached verification checkouts, run digests and acceptance revalidation improve accidental-tampering detection. They do not authenticate state against a writer who controls the database, public-key binding and event chain | Source; two selected integrity regressions executed |
| COR-06 worktree adoption | Precreated reserved branches are refused; selected regression passed. Shared Git metadata remains writable by same-identity workers | Source; independently executed regression |
| COR-11 orphaned workers | Process-group handling improves ordinary POSIX cleanup; Windows grandchildren and deliberately escaped process groups are not strong containment | Source; reused evidence; Windows limitations documented |

Replay disposition: existing outputs demonstrate rejection of transplanted, wrong-key, wrong-checkpoint, expired and old-configuration authorization records through `authorized()`. Valid same-operation approvals are deliberately reusable. No mathematical attack or cryptanalytic validation of the signature primitive was performed. The newly reproduced issue is application gate enforcement, not a signature forgery.

## 3. Evidence reviewed and reused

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

## 5. Findings and minimum corrections

### QA01-01 — HIGH; release-blocking: final decision accepts expired required approvals

Source: `harness/core.py:956` counts pending rows; `:962–977` completes after local verification without rechecking every required approval through `authorized()`.

Reproduction: create an agent task requiring `publish` and `deploy`; complete local verification; approve the first decision with a short expiration; let it expire; confirm `authorized(first_operation, task, exact_head)` is false; approve the second decision.

Observed: `earlier_authorized: false`, task state `COMPLETED`.

No database tampering or invalid signature is required. This violates expiry semantics even in cooperative use. Expiry checks in the lookup routine do not protect a completion path that omits that routine.

Minimum correction: make every non-HUMAN completion path use one acceptance predicate covering current trust, exact checkpoint/evidence, all configured and dynamically required approvals, expiry, denials and protected changes. Re-request expired authorization rather than repeatedly selecting an approved-but-expired row or treating absence of pending rows as authorization. Preserve the intended separate HUMAN-task behavior with explicit owner checks. Add the two-approval expiry regression with expected refusal to complete.

### QA01-02 — HIGH; release-blocking: approval completion omits hosted gate; success cache never expires

Source: `harness/core.py:970–977` does not call the hosted release gate. `harness/hosted_ci.py:165–166` returns prior ELIGIBLE before checking its age; `poll_seconds` bounds only other cached results.

Reproduction A: configure tier-4 task, one owner approval and a file-backed hosted source. Publish a successful check snapshot for its exact candidate SHA. Verify and accept until AWAITING_APPROVAL. Replace the snapshot with a newer failed check at that same SHA. Force a fresh gate evaluation, obtaining BLOCKED. Approve the pending owner decision.

Observed: fresh gate `BLOCKED`, task `COMPLETED`.

Reproduction B: configure `poll_seconds: 0`; observe success; change that exact-SHA snapshot to failure; call normal gate, then force refresh.

Observed: normal gate `RELEASE_ELIGIBLE`, `cached: true`; forced gate `BLOCKED`.

A check rerun, revoked external condition or newly applicable server rule can change release eligibility without changing the commit. The file source is an expressly supported deterministic fixture; no GitHub mutation was used.

Minimum correction: reapply the release gate immediately before completion, including after owner decisions; apply a bounded freshness policy to successes as well as failures, and refresh at final acceptance according to that policy. Retain per-SHA/configuration caching and bounded polling. Add both reproductions as negative acceptance tests. Also test changed/unknown required branch rules after a formerly green observation.

### QA01-03 — HIGH deployment prerequisite; mandatory specification deficiency: separate-account recommendation is not a configured isolation boundary

Source: `harness/adapters.py:150` launches Popen with the current process identity; executor spawning likewise provides no distinct worker identity. `inside()` resolves paths at validation time but cannot constrain arbitrary worker filesystem operations. The security model correctly disclaims hostile same-user tampering, yet recommends separate worker access without an executable account/ACL handoff procedure.

This is a surviving SEC-03 gap, not a newly discovered exploit. Simply starting the entire harness as an “agent account” still gives that harness's workers access to its authoritative state. A separate account needs separation between the trusted controller and untrusted workers/checks, not just separation from the owner's desktop account. Shared Git metadata, verification directories, credential stores, sockets and executable locations need appropriate access controls too.

Minimum release decision: explicitly restrict any preliminary release to cooperative, trusted local workflows, or supply and demonstrate a supported controller/worker isolation deployment. For the untrusted-worker claim, demonstrate denied writes/reads to controller state, owner keys, credentials, harness binaries and authoritative evidence, while allowing assigned worktree edits and handoff delivery. No production credentials in candidate-executing processes. A manually dispatched worker/VM workflow is acceptable if documented and verified; a new general sandbox platform is not required by this recommendation.

Windows/macOS `network:false` is not network denial. Windows file creation mode does not independently establish an account-specific ACL; inherited profile ACLs need deployment verification. Windows process-tree cleanup remains best effort. These limits must remain visible and prevent stronger containment claims.

### QA01-04 — MEDIUM; mandatory security design correction: custom cryptography remains an assurance dependency

`harness/authz.py` implements signing, key generation and private-key sealing itself, under the repository's stdlib-only rule. Documentation explicitly states it lacks specialist review. Passing signature roundtrip and file-sealing tests do not supply production cryptographic assurance.

Recommendation: replace the custom signing and sealing implementation with an established, maintained cryptographic library and its supported key-serialization/encryption APIs. Preserve exact application payload binding, version the key format and provide an explicit migration/rotation path. Keep test-only small-key settings out of production policy. This is a defensive dependency and implementation recommendation, not a claim that a signature was broken or an assessment of the underlying mathematical hardness.

Owner decision required: approve a narrow exception to the stdlib-only constraint or choose an established external signing/key-store integration. The auditor cannot waive that repository constraint or grant production cryptographic assurance. For a cooperative-only prototype, document this as unresolved rather than asserting hostile-agent protection.

### QA01-05 — LOW; non-blocking improvement: approval documentation overstates signed/enforced fields

`docs/APPROVAL_POLICY.md` says the reason is signed. `authz.approval_payload()` omits reason. Scope and restrictions are included in the signed record, but `authorized()` matches operation, target, checkpoint and expiry; it does not interpret arbitrary restriction text or select by scope.

Minimum correction: bind the presented decision reason to the signed statement or correct the claim. Define enforceable typed restrictions if any are required; otherwise label restriction prose as owner-facing conditions, not automatically enforced authorization. Do not imply signing metadata makes its semantics executable.

No optional enhancements are required for this workstream. A general interpreter-parser expansion, new sandbox framework or unrelated efficiency redesign is outside scope.

## 6. Security boundary assessment

| Area | Enforceable claim at this checkpoint | Limit |
|---|---|---|
| Owner/agent authorization | Valid signed records checked by a trusted controller; ordinary name/env substitutions refused | Completion bug above; no same-identity hostile-process boundary |
| Command manifests | Signed definition and pinned entry-file checks; executable path resolution constrained | Path pinning is not executable-content immutability; tool installations must be trusted and protected |
| Filesystem links | Static traversal/link escape refusal in `inside()` | No filesystem sandbox; link races, arbitrary subprocess I/O and shared Git storage require OS isolation |
| Environment/credentials | Reduced environment; optional scratch HOME; inherited Git helper/signing/push restrictions | HOME isolation off by default; scripts can change environment and read accessible files/sockets |
| State/evidence | Immutable SQL triggers, run/log digests and event-chain checks detect ordinary modifications | A writer controlling DB, source and trust binding can replace the authority; hashes are not external authentication |
| Worker isolation | Separate worktrees, assignment fencing and POSIX process groups | Popen retains OS identity; Windows descendants and hostile detached processes are not securely contained |
| Branch protection | Reads required check names when configured; unknown-rule handling can fail closed | Does not configure protection or prove all no-direct-push/admin-bypass settings; O-02 remains an owner gate |

GitHub returned 403 “Resource not accessible by integration” for branch-protection read. This means **unknown**, not “protection absent.” A successful CI run does not establish branch protection. The configured gate's acceptance of readable rules/check names is not a complete deployment-policy audit.

## 7. Original weighted rubric

Only Security & authorization is rescored. Original weight: 20%; original A raw 5.5/10, weighted 11/20. Targeted current score: **6.5/10, weighted 13/20**. This reflects signed provenance, exact-checkpoint evidence, redaction and clearer residual claims, constrained by confirmed acceptance bypasses, deployment separation and custom-crypto assurance gaps.

All other original categories remain outside this workstream. No revised overall /100 score is issued, and the historic 69.75/100 must not be presented as a new overall assessment. Critical defects override numerical scores.

## 8. Owner decisions and coordinator handoff

Required owner decisions:

- O-01: cooperative local prototype versus demonstrated controller/worker isolation for untrusted code; select OS/VM deployment and credential policy.
- O-02: configure/attest required `required` check, direct-push restrictions and applicable bypass policy. Read-only access here could not verify protection.
- O-03: per-project hosted release requirements; local-only release must be an explicit project decision.
- Cryptographic dependency exception or established external key/signing integration.
- O-04 real-provider trial remains unperformed; O-05 acceptance remains entirely with the owner.

Coordinator handoff:

```yaml
workstream: QA.01
checkpoint: f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc
verdict: REVISE
owner_acceptance: not_granted
remote_mutations: none
full_suite_rerun: false
hosted_ci_triggered: false
verification:
  independently_executed: 4 selected regressions; 3 defect reproductions
  inspected_source: security authorization, executor, adapter, evidence and hosted gate paths
  verified_existing: exact-SHA six green GitHub check-runs; PR/ref metadata
  reused: original comparison and recorded adversarial/final-rerun evidence
  limitations: Linux-only local execution; branch-protection API 403; no ACL/account/provider trial
release_blockers:
  - QA01-01 expired required authorization accepted on final decision
  - QA01-02 hosted gate omitted after approval and successful cache unbounded
mandatory_security_decisions:
  - QA01-03 deployment scope and demonstrated separation before untrusted-worker release
  - QA01-04 established crypto integration / dependency exception
non_blocking:
  - QA01-05 signed reason and restriction semantics documentation
next_assignment:
  - Repair shared final acceptance predicate and bounded hosted freshness
  - Run only targeted negative and affected regression cases
  - Resolve deployment and cryptographic dependency decisions
  - Request focused independent reassessment of changed security paths
stop: assigned workstream complete; no implementation or owner acceptance
```
