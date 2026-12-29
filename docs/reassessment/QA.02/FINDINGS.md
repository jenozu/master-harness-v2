# QA.02 findings


### QA02-F1 — HIGH / release-blocking: dependency selection does not invalidate dependent evidence

Source: `harness/ci.py` dependent traversal; `harness/executor.py:339–358`; `harness/core.py:702–757`.

The planner traverses configured component dependencies, but key_parts only fingerprints each command's explicit inputs plus a fixed lockfile list. It does not include the component dependency closure. A configured dependency chain therefore selects consumers but can reuse their stale passes. The task-level reproduction passed with two stale checks; fresh consumer execution failed.

Manual inputs can include the entire transitive dependency closure and avoid this fixture. However, the harness neither derives that closure nor validates its completeness, and the trusted component graph already states the missing dependencies. This is a correctness defect in the claimed dependency-aware verification, not evidence that component selection is absent.

Correction: bind cache validity to a sound dependency closure, or conservatively rerun consumers when that closure is incomplete. Version/invalidate prior keys after changing this policy. Add direct/transitive tests comparing reuse-enabled and forced execution outcomes, including a passing producer check with failing consumer checks. Do not weaken script pinning.

### QA02-F2 — HIGH / release-blocking: conservative escalation can collapse back into reuse

Source: `harness/ci.py` conservative fallback and `harness/core.py` required_checks/verify; executor.key_parts.

Unmapped/shared configuration changes select every mandatory check, but the selection reason is not passed to the reuse policy. A change to tsconfig.json outside scoped inputs leaves every key unchanged. Thus “everything selected” does not establish “everything invalidated or executed.” Unknown impact cannot justify declaring all earlier evidence unaffected.

Correction: propagate conservative invalidation into execution, use a whole-tree/global configuration epoch, or conservatively include uncertain inputs. Cover unmapped paths, relevant compiler/test configs, workflow/security/build changes, missing component maps and changed dependency declarations. Explain selection and reuse separately. A force-run policy is acceptable where precise dependency analysis is unavailable.

### QA02-F3 — HIGH / release-blocking: actual environment is wider than the fingerprint

Source: `harness/executor.py:33–38,107–128,339–358`.

Execution inherits BASE_ENV, including LANG and LC_ALL, but evidence hashes only explicitly declared env_passthrough values plus manifest definition. A locale-sensitive check reused its old pass after LANG changed; forced execution failed.

Source inspection also shows only host Python version and OS/machine in key_parts. Node/TypeScript/compiler/runtime versions are not automatically fingerprinted; executable trust checks compare resolved paths, which does not establish an unchanged binary/version at the same path. That runtime-upgrade case was not independently executed.

Correction: fingerprint effective execution environment and relevant toolchain identities, or constrain execution to an explicitly modeled stable environment. Include compatible cache versioning and tests for inherited locale, declared passthrough, runtime/tool upgrades and package/compiler configuration. Preserve redaction and credential boundaries.

### QA02-F4 — HIGH / release-blocking: release:true does not imply mandatory local escalation

Source: `harness/config.py` task normalization; `core.py:702–708,756–757`; `hosted_ci.required`.

release:true triggers hosted gating when configured, but local selection and exact-key scope test only tier>=4. A release:true task defaults to tier 1, can omit another mandatory local check, and passes its limited verification. CLI ci.plan --release is a separate correct path and does not fix task verification semantics.

Correction: normalize release tasks to tier 4, apply release semantics consistently to selection/key scope/acceptance, or reject release:true with an incompatible tier. Regression: omitted mandatory failing check prevents a release:true checkpoint from passing. Continue requiring configured hosted results at the exact SHA.

### QA02-F5 — MEDIUM / mandatory specification deficiency: planner overstates evidence applicability

Source: `harness/ci.py:100–105`, `incremental.reassessment`.

ci.plan queries PASSED and dirty=0 directly and emits “still applies”; it does not verify checkout provenance, row/event integrity or logs. After tampering with stdout, actual incremental.decide correctly requested run while ci.plan still labeled the old run applicable. The reassessment packet incorporates this impact output, so reviewers can receive a misleading reuse claim.

Correction: share the validated eligibility routine or label these entries unvalidated candidates. Keep actual execution's existing fail-closed behavior. Test corrupt logs, rewritten rows and non-verification checkouts in both planner and packet output.

### QA02-N1 — non-blocking improvement: documentation and measurement precision

Fix the broken benchmark link. Explain that benchmark verification seconds exclude pre-verification checkout creation and broader orchestration. Metrics emitted only after run_checks returns omit unfinished verification attempts; retry attempts may also be narrower than returned-result counts. Do not label these totals complete end-to-end resource consumption. B-03's mode/type omission is source-confirmed in tracked(): blob IDs omit mode/type in scoped keys; it merits mandatory key-hardening review rather than assuming it can never affect correctness. No mode/type failure reproduction was run here.

