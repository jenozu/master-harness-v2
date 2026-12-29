# QA.01 findings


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

