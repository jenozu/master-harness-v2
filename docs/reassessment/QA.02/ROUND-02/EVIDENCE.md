# ROUND-02 evidence


Linux Python 3.12 environment. Ran exactly the IM02Incremental class (10 tests), two QA02-F4 methods in IM01Acceptance, the existing benchmark, and two narrowly adapted synthetic residual reproductions. Twelve implementation regressions passed. Two residual tests passed by asserting the still-defective behavior; they are **not** correctness passes. Test output retained alongside this report.

Commands from the pinned repository root:

```
PYTHONPATH=tests python -m unittest test_final_corrections.IM02Incremental test_final_corrections.IM01Acceptance.test_qa02_f4_release_tasks_run_every_mandatory_local_check test_final_corrections.IM01Acceptance.test_qa02_f4_release_with_a_lower_tier_is_rejected -v
python benchmarks/incremental.py
python /path/to/reproductions/qa02_round2_residuals.py
```

The residual fixtures adapt the original shared-input consumer and inherited-LANG patterns. They do not require new services, credentials or language runtimes. Run from the pinned repository root. Each creates disposable local repositories using existing tests/support.py.

Benchmark independently reproduced **36 selected, 11 executed, 25 reused**, verification calls **6.84 seconds**. The original 6.46-second result and implementer's 5.96-second result are machine-specific evidence, not performance regressions. Safe mapped-component/docs reuse remains functional. These sleep-based checks do not prove language dependency inference or token/cost savings. Manual component maps, scoped inputs and declared toolchains remain required; whole-tree fallback is available but not enforced for missing maps.


## Provenance


Independently executed: the 12 named correction regressions, existing benchmark, two adapted reproductions.
Independently inspected: original published REPORT/FINDINGS/EVIDENCE/HANDOFF and reproduction material; final-corrections README, register and evidence; pinned differences in executor, ci, incremental, gitops, config and relevant core verification callers; CI optimization documentation.
Reused: historical QA.02 evidence for unchanged scope and original rubric provenance; implementer final-corrections records used as claims to check, not independent execution. Original report remains authoritative for the earlier SHA only.
Hosted status checked **once** via GitHub: run 52605962433 had exact head SHA 46401cfe21fbf53d2bcc75d903c04f2a755a6937, status **queued**, conclusion null. No waiting, polling, CI trigger or claim of hosted success. Earlier green CI cannot establish this new SHA's acceptance.
Unperformed: full suite, actual Node/TypeScript compilation, local Windows/macOS execution, real providers, token/cost measurement, B-01 intermittent-failure reproduction, new broad review. D.01 cryptographic implementation was not assessed here.

## Rubric and coordinator handoff

No new overall weighted score is justified by this correction-only scope. Preserve historical-only raw/weighted entries: verification quality 6.5/10 => 6.50 of 10; specification compliance 7/10 => 7 of 10; architecture 8/10 => 12 of 15. These are original audit provenance, not new checkpoint scores. Material defects override scores.

Keep MH2-R15 open for F2/F3. No new owner decision is needed to establish that stale passes violate the requirement. Coordinator should authorize only their narrow corrections and subsequent correction checks; this agent stops after publication. QA.01 must reconcile security gates under D.01/D.02 and QA.03 lifecycle changes independently. Hosted completion and final owner acceptance remain separate outstanding gates.
