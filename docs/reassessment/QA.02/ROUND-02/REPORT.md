# G3f — QA.02 ROUND-02

Verdict: **REVISE** against restricted V2.0. No owner acceptance granted.

Previous audited checkpoint: f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc.
Correction checkpoint independently checked out: **46401cfe21fbf53d2bcc75d903c04f2a755a6937**, matching fetched build/v2.
Original report and evidence remain preserved in the parent QA.02 directory. This is bounded correction verification, not a new audit. Owner D.02's cooperative deployment scope does not waive evidence-validity requirements.

## Dispositions

| Finding | Status | Evidence and remaining work |
|---|---|---|
| QA02-F1 HIGH | VERIFIED_RESOLVED | dependency_closure adds direct/transitive component inputs; closure and policy version enter keys. Independent transitive and task-level regressions pass, including previously false-green task now failing. |
| QA02-F2 HIGH | PARTIALLY_RESOLVED | mapped uncertainty, tsconfig and shared configuration invalidate correctly; unrelated mapped components/docs still reuse. However relevant() returns False for unknown non-config files when no component map exists. Missing-map conservative planning therefore still collapses into unsafe reuse. |
| QA02-F3 HIGH | PARTIALLY_RESOLVED | inherited LANG, declared toolchain binary identity, missing-tool fail-closed behavior and file modes now covered. But TEMP/TMP/TMPDIR are explicitly omitted from inherited identity while environment() still passes them to checks. TMPDIR stale-pass reproduction succeeds. |
| QA02-F4 HIGH | VERIFIED_RESOLVED | release:true normalizes to tier 4; explicit lower tier rejected. Mandatory failing web check prevents release task pass. Both targeted regressions independently pass. |
| QA02-F5 MEDIUM | VERIFIED_RESOLVED | ci.plan now calls Executor.reusable and labels unchecked candidates; corrupted-log/manual-checkout planner and reassessment regression independently passes. |
| QA02-N1 non-blocking | PARTIALLY_RESOLVED | docs now describe timing exclusions, policy v2 and no cost/token claims; mode/type fingerprinting and policy-version regressions pass. Original remediation index benchmark link remains unchanged and incorrect. Interrupted attempts/retry totals remain narrower than complete resource accounting; documentation does not comprehensively state that caveat. |

## Executed verification

Linux Python 3.12 environment. Ran exactly the IM02Incremental class (10 tests), two QA02-F4 methods in IM01Acceptance, the existing benchmark, and two narrowly adapted synthetic residual reproductions. Twelve implementation regressions passed. Two residual tests passed by asserting the still-defective behavior; they are **not** correctness passes. Test output retained alongside this report.

Commands from the pinned repository root:

```
PYTHONPATH=tests python -m unittest test_final_corrections.IM02Incremental test_final_corrections.IM01Acceptance.test_qa02_f4_release_tasks_run_every_mandatory_local_check test_final_corrections.IM01Acceptance.test_qa02_f4_release_with_a_lower_tier_is_rejected -v
python benchmarks/incremental.py
python /path/to/reproductions/qa02_round2_residuals.py
```

The residual fixtures adapt the original shared-input consumer and inherited-LANG patterns. They do not require new services, credentials or language runtimes. Run from the pinned repository root. Each creates disposable local repositories using existing tests/support.py.

Benchmark independently reproduced **36 selected, 11 executed, 25 reused**, verification calls **6.84 seconds**. The original 6.46-second result and implementer's 5.96-second result are machine-specific evidence, not performance regressions. Safe mapped-component/docs reuse remains functional. These sleep-based checks do not prove language dependency inference or token/cost savings. Manual component maps, scoped inputs and declared toolchains remain required; whole-tree fallback is available but not enforced for missing maps.

## Remaining blockers and corrections

**QA02-F2:** With no components, cache a command with inputs api/** that also reads shared/x.py. Commit BUG into shared/x.py. ci.plan reports conservative missing-map uncertainty; reused execution returns PASSED, forced execution returns FAILED. Fix missing/incomplete-map uncertainty with whole-tree inputs or force-run escalation; do not call it safe solely because the manifest is trusted. Acceptance: the same fixture invalidates the cached result and returns FAILED, while mapped unrelated changes retain safe reuse. Source: executor.relevant(), ci.plan(), core.required_checks(). The new implementation test explicitly expects unrelated unknown files to reuse without a map; that expectation must be reconsidered rather than used as proof of conservative correctness.

**QA02-F3:** Cache a check requiring TMPDIR=/tmp/qa02-stable, then change it to /tmp/qa02-changed. incremental.decide returns reuse, cached execution PASSED, forced execution FAILED. Fix by including inherited temporary-directory variables in the effective fingerprint, or supply a stable modeled environment and ensure execution actually receives it. Acceptance: changes to every inherited TEMP/TMP/TMPDIR value visible to the child invalidate affected evidence; preserve safe reuse for identical effective environments. Source: executor.environment_identity() and environment(). No claim made about malicious binary timestamp preservation or unrelated toolchain enhancements.

**QA02-N1:** Fix the remediation index's benchmark link and qualify incomplete/retried attempt metrics; no new benchmarking program needed.

Tier-4 exact-checkpoint verification and configured hosted gates remain important containment. They do not cure unsafe lower-tier reuse and were not weakened. Security/authorization or orchestration changes belong to QA.01/QA.03, not this workstream.

## Evidence classification and limits

Independently executed: the 12 named correction regressions, existing benchmark, two adapted reproductions.
Independently inspected: original published REPORT/FINDINGS/EVIDENCE/HANDOFF and reproduction material; final-corrections README, register and evidence; pinned differences in executor, ci, incremental, gitops, config and relevant core verification callers; CI optimization documentation.
Reused: historical QA.02 evidence for unchanged scope and original rubric provenance; implementer final-corrections records used as claims to check, not independent execution. Original report remains authoritative for the earlier SHA only.
Hosted status checked **once** via GitHub: run 52605962433 had exact head SHA 46401cfe21fbf53d2bcc75d903c04f2a755a6937, status **queued**, conclusion null. No waiting, polling, CI trigger or claim of hosted success. Earlier green CI cannot establish this new SHA's acceptance.
Unperformed: full suite, actual Node/TypeScript compilation, local Windows/macOS execution, real providers, token/cost measurement, B-01 intermittent-failure reproduction, new broad review. D.01 cryptographic implementation was not assessed here.

## Rubric and coordinator handoff

No new overall weighted score is justified by this correction-only scope. Preserve historical-only raw/weighted entries: verification quality 6.5/10 => 6.50 of 10; specification compliance 7/10 => 7 of 10; architecture 8/10 => 12 of 15. These are original audit provenance, not new checkpoint scores. Material defects override scores.

Keep MH2-R15 open for F2/F3. No new owner decision is needed to establish that stale passes violate the requirement. Coordinator should authorize only their narrow corrections and subsequent correction checks; this agent stops after publication. QA.01 must reconcile security gates under D.01/D.02 and QA.03 lifecycle changes independently. Hosted completion and final owner acceptance remain separate outstanding gates.
