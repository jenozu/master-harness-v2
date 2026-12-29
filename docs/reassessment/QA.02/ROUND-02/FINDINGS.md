# ROUND-02 finding dispositions


| Finding | Status | Evidence and remaining work |
|---|---|---|
| QA02-F1 HIGH | VERIFIED_RESOLVED | dependency_closure adds direct/transitive component inputs; closure and policy version enter keys. Independent transitive and task-level regressions pass, including previously false-green task now failing. |
| QA02-F2 HIGH | PARTIALLY_RESOLVED | mapped uncertainty, tsconfig and shared configuration invalidate correctly; unrelated mapped components/docs still reuse. However relevant() returns False for unknown non-config files when no component map exists. Missing-map conservative planning therefore still collapses into unsafe reuse. |
| QA02-F3 HIGH | PARTIALLY_RESOLVED | inherited LANG, declared toolchain binary identity, missing-tool fail-closed behavior and file modes now covered. But TEMP/TMP/TMPDIR are explicitly omitted from inherited identity while environment() still passes them to checks. TMPDIR stale-pass reproduction succeeds. |
| QA02-F4 HIGH | VERIFIED_RESOLVED | release:true normalizes to tier 4; explicit lower tier rejected. Mandatory failing web check prevents release task pass. Both targeted regressions independently pass. |
| QA02-F5 MEDIUM | VERIFIED_RESOLVED | ci.plan now calls Executor.reusable and labels unchecked candidates; corrupted-log/manual-checkout planner and reassessment regression independently passes. |
| QA02-N1 non-blocking | PARTIALLY_RESOLVED | docs now describe timing exclusions, policy v2 and no cost/token claims; mode/type fingerprinting and policy-version regressions pass. Original remediation index benchmark link remains unchanged and incorrect. Interrupted attempts/retry totals remain narrower than complete resource accounting; documentation does not comprehensively state that caveat. |


## Required corrections


**QA02-F2:** With no components, cache a command with inputs api/** that also reads shared/x.py. Commit BUG into shared/x.py. ci.plan reports conservative missing-map uncertainty; reused execution returns PASSED, forced execution returns FAILED. Fix missing/incomplete-map uncertainty with whole-tree inputs or force-run escalation; do not call it safe solely because the manifest is trusted. Acceptance: the same fixture invalidates the cached result and returns FAILED, while mapped unrelated changes retain safe reuse. Source: executor.relevant(), ci.plan(), core.required_checks(). The new implementation test explicitly expects unrelated unknown files to reuse without a map; that expectation must be reconsidered rather than used as proof of conservative correctness.

**QA02-F3:** Cache a check requiring TMPDIR=/tmp/qa02-stable, then change it to /tmp/qa02-changed. incremental.decide returns reuse, cached execution PASSED, forced execution FAILED. Fix by including inherited temporary-directory variables in the effective fingerprint, or supply a stable modeled environment and ensure execution actually receives it. Acceptance: changes to every inherited TEMP/TMP/TMPDIR value visible to the child invalidate affected evidence; preserve safe reuse for identical effective environments. Source: executor.environment_identity() and environment(). No claim made about malicious binary timestamp preservation or unrelated toolchain enhancements.

**QA02-N1:** Fix the remediation index's benchmark link and qualify incomplete/retried attempt metrics; no new benchmarking program needed.

Tier-4 exact-checkpoint verification and configured hosted gates remain important containment. They do not cure unsafe lower-tier reuse and were not weakened. Security/authorization or orchestration changes belong to QA.01/QA.03, not this workstream.

