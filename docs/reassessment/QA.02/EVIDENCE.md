# QA.02 evidence


| Class | Evidence | Treatment |
|---|---|---|
| Independently inspected source | AGENTS.md, STATE, ROADMAP, authoritative specification §§18,20–23, remediation index/instructions/checklist/matrix/compliance/decision register, EVIDENCE_LEDGER, CI_OPTIMIZATION; incremental.py, ci.py, relevant executor/core/verification/config/context/gitops code; eight incremental regressions and benchmark | Used to trace the actual selection, key generation, reuse, verification and reporting paths |
| Verified existing evidence | GitHub run 52558490236 and its job results, retrieved through GitHub connector | Exact head SHA matches requested checkpoint. changes, Ubuntu 3.10/3.12, Windows 3.12, macOS 3.12 and required all completed successfully. Job steps show full unittest invocation succeeded. Existing hosted evidence reused; no new run triggered |
| Reused evidence | Original comparative audit at audit/independent-comparison; original finding matrix; independent verification round-1/round-2 summaries and implementer final-rerun inventory | Historical context only. Their independent status remains attributable to their original authors. Final reruns are explicitly implementer evidence, not this auditor's independent execution |
| Independently executed | Eight test_incremental tests; three Evidence tests and one ReleasePlan test; supplied benchmark; targeted dependency/configuration/environment/planner/release fixtures | Results below and reproduction appendix |
| Unverified claims | Broad mixed-language correctness, actual AI token/cost reduction, real-provider context savings, all historical adversarial outputs, non-root capability behavior | No acceptance inferred |
| Environmental limitation | Initial ordinary HTTPS clone hit local certificate-chain error; one clone used invocation-scoped TLS verification override | Source checkpoint also corroborated through GitHub connector. No persistent Git setting changed |

The requested `docs/remediation/benchmarks/incremental.py` does not exist at this checkpoint. The index's relative link is wrong; the actual executable is `benchmarks/incremental.py`. Recorded output is `docs/remediation/verification/benchmark-incremental.json`.

B-01: the ledger records one unidentified intermittent failure, followed by unsuccessful reproduction attempts. This is an unresolved traceability gap, not proof of a current reproducible blocker. I did not attempt to reproduce it or rerun full suites. Preserve verbose output on subsequent justified runs.

## 3. Original findings: current disposition within QA.02

| Original finding | Current targeted disposition |
|---|---|
| COR-07 evidence provenance / §22 input validity | Digest/log corruption checks work in the targeted regressions, but **partially resolved overall**: incomplete dependency/environment fingerprints allow stale passes |
| COR-10 under-classified CI plan | Direct/transitive dependent selection and cumulative release planning work. **Partially resolved overall**: conservative selection does not invalidate scoped cached results; release:true task semantics differ from tier 4 |
| COR-01 exact-checkpoint validity | Existing verification rows and post-check safeguards retained; source inspected and applicable evidence reused. Tier-4 exact-commit keys remain conservative. Scoped-key correctness is still insufficient; no broad closure granted |
| SEC-06 hosted gate | Existing exact-SHA hosted gate retained; source and successful hosted evidence reused. This audit did not retest every hostile GitHub response or inspect branch-protection settings |
| SEC-07 verification script integrity | Script pinning retained. No request to weaken it; dependency fixes must preserve it |
| MH2-R15 / R16 | R15 must reopen. R16's documented evidence inventory and bounded review policy are useful, but do not establish full correctness or measured AI savings |

## 4. Independently executed targeted verification

- `PYTHONPATH=tests python -m unittest test_incremental -v`: **8/8 pass**.
- `PYTHONPATH=tests python -m unittest test_adversarial_integrity.Evidence test_adversarial_integrity.ReleasePlan -v`: **4/4 pass**.
- Benchmark: **36 selected, 11 executed, 25 reused**, six tasks COMPLETED; verification-time sum **6.46 seconds** here versus recorded **5.33 seconds**. Counts reproduce; timing is machine-specific.
- Direct and transitive dependency fixture: planner selected shared → api → web. Reuse engine ran shared and reused api/web. Explicit non-reuse execution of api/web **failed**.
- Task-verification variant: shared's existence check legitimately passes while consumers reject the changed content. `Harness.verify(CHANGE)` returned **PASSED**, selecting 3, executing 1 and reusing 2 stale consumer passes.
- Unmapped tsconfig.json change: planner selected all three checks; reuse engine nevertheless proposed reusing all three. This test establishes ignored configuration invalidation, not an actual TypeScript compilation failure.
- Inherited LANG change: reuse returned **PASSED**; same check with reuse disabled **FAILED**.
- Corrupted saved stdout: actual incremental decision correctly became run, but ci.plan still described that evidence as applicable.
- `release:true` with default tier 1: required_checks returned only api, omitted mandatory web, and verify returned **PASSED** despite web's deliberately failing input. No hosted gate was bypassed or disabled; none was configured in this fixture.


## Benchmark and limitations
 Benchmark validity, languages and AI efficiency

The count arithmetic is genuine: six initial executions plus five subsequent single-component executions = 11; five reuses in each later verification = 25. This proves persistent reuse works in the intentionally isolated fixture. It is **not** a representative dependency correctness benchmark: six independent directories, manually declared inputs, one sleep/print script, no consumer imports, compiler configuration, runtime transitions or real test semantics. The declared check inputs even exclude the shared check script; script pinning provides a separate protection.

The 14.4 seconds comparison is 36 × 0.4 seconds of synthetic sleep, not an independently measured identical no-cache end-to-end control. Do not publish a general speedup ratio from comparing that number with partial verification wall time. Counts are valid within their stated scope; broad efficiency benefits remain conditional on sound invalidation.

Python, JavaScript and TypeScript file extensions have no special dependency interpretation in this keying logic. The generic command runner and manual path maps can support any of them, but no parser or compiler graph automatically establishes imports, project references, dynamic dependencies or generated fixtures. Whole-tree hashing is a safer conservative fallback with less reuse. Mixed-language generalization requires manually complete declarations today, and relevant non-Python runtime identities remain unmodeled.

AI context: focused packets, dependency handoff summaries, persisted continuation and configurable context budgets reduce opportunities for repeated loading. The reassessment command provides a useful manual review packet. It is not automatically a cache of semantic reviews, and no measured token/context-read/provider-call reduction is supplied. The demonstrated savings primarily concern deterministic check execution. Repeated mandatory project instructions can still be included in newly built packets. Source review and ledger policy support bounded work, not a measured AI savings claim.


## Source references


- [Pinned source](https://github.com/jenozu/master-harness-v2/tree/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc)
- [Evidence key implementation](https://github.com/jenozu/master-harness-v2/blob/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc/harness/executor.py#L339-L358)
- [Task check selection](https://github.com/jenozu/master-harness-v2/blob/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc/harness/core.py#L702-L717)
- [CI planner](https://github.com/jenozu/master-harness-v2/blob/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc/harness/ci.py)
- [Hosted CI reused](https://github.com/jenozu/master-harness-v2/actions/runs/52558490236)
- [Original comparative audit](https://github.com/jenozu/master-harness-v2/blob/audit/independent-comparison/docs/audits/INDEPENDENT_COMPARATIVE_AUDIT.md)

