# Rust native engine — read-only feasibility assessment

**Date:** 2026-12-29 | **Decision:** conditional feasibility, no implementation or release approval.
**Repository:** jenozu/master-harness-v2 | **Reviewed branch:** build/v2
**Pinned source:** [ce4741de93964818259e74bcf9514fa051587041](https://github.com/jenozu/master-harness-v2/commit/ce4741de93964818259e74bcf9514fa051587041), tree 66e484525d70ad3e3363d1da429ba3b574c23b53.
**Scope:** read-only source/QA review; disposable synthetic Python benchmarks; documentation only. No Rust prototype, no production change, no real provider/local owner-key trial, no release test rerun, no merge.

## Decision

Keep Python as the policy/controller and authoritative database writer. First benchmark and improve Python algorithms, then consider a separately built Rust executable as an independent, advisory evidence auditor. A second native process supervisor is a promising V2.1 security/quality improvement, subject to real OS containment acceptance. A narrow pure-computation extension is a fallback only if profiling justifies it. No full rewrite. Rust cannot make an LLM, network service, external test, or Git child process intrinsically faster. It also cannot prove undeclared dependencies or create OS isolation by itself.

Measured: six-component incremental workload avoided 25/36 executions; median verification 6.49 s. At 1,000 synthetic independent tasks, overlap detection took 2.233 s median; at 10,000 paths x six commands, relevance checks took 8.987 s median. These are Python baseline observations, not Rust speedups. See [BENCHMARKS](BENCHMARKS.md) and raw evidence. Performance opportunities exist, but a better algorithm may beat a language port.

## Source coverage and traceability

93 files retrieved at pinned SHA via connector and verified against the Git tree's blob hashes (SHA-1 of Git blob header plus raw bytes). The separately retrieved spec was read without independent byte verification. Direct clone failed TLS verification; no TLS bypass. Source, tests and release docs inspected; this is architecture feasibility, not exhaustive line-level security certification. Repository instructions: standard library only plus authorized cryptography; Rust would require a separate owner exception, toolchain and supply-chain policy. See [AGENTS](https://github.com/jenozu/master-harness-v2/blob/ce4741de93964818259e74bcf9514fa051587041/AGENTS.md), [STATE](https://github.com/jenozu/master-harness-v2/blob/ce4741de93964818259e74bcf9514fa051587041/docs/STATE.md), [ROADMAP](https://github.com/jenozu/master-harness-v2/blob/ce4741de93964818259e74bcf9514fa051587041/ROADMAP.md).

| Actual source area | Existing behavior / constraint | Proposed treatment |
|---|---|---|
| harness/executor.py (evidence_key, relevant, key_parts, environment_identity, run) | Policy 3 exact/scoped/whole-tree content, command, environment, declared tool identities; conservative uncertainty; repeated Git and path calculations | Optimize immutable snapshot/batched Git in Python first; optional pure native calculator with differential parity |
| harness/executor.py (_spawn, _pump), netns_exec.py | Structured argv, filtered env, bounded output, timeout/process cleanup, isolation policy | Standalone native supervised process; no silent fallback or weaker policy |
| harness/incremental.py, verification.py | Decide reuse, immutable run references, revalidate evidence and digests; clean checkpoint requirements | Independent read-only auditor, never translates a failed result into PASS |
| harness/graph.py, util.py | Recursive cycle validation, ancestor walks, pairwise scope overlap, Unicode case-folded path patterns | Improve complexity/indexing first; native matcher only after exact semantics tests |
| harness/core.py, db.py | Transactional claims, fencing, leases, resource reservations, state transitions, SQLite WAL/full sync, immutable run/verification records | Retain one Python authority; Rust must not be second DB writer |
| harness/scheduler.py, adapters.py | Worker concurrency, polling, cancellation, manual/mock/process providers, retain claims on uncertain termination | Keep scheduling policy in Python; stronger native lifecycle control, then bounded external waits |
| harness/gitops.py, ci.py, hosted_ci.py | Git object/checkpoint identity, worktree/diff checks, required CI at exact SHA; ci.plan also records metadata | Git CLI initially; never call mutating planner in auditor; read checks only |
| harness/authz.py | Ed25519 approval verification, encrypted PKCS8; signed exact scope binding | Public-key verify only if approved; no new signing protocol or secret access |
| harness/config.py, contracts.py, state.py | Contract/state validation and typed rules | Versioned schema DTOs; independent policy mapping; preserve authority |
| harness/cli.py, dashboard.py, report.py, context.py, discover.py | User interface, context, reporting, migration | Keep Python; not demonstrated bottlenecks |

### Findings and ranking

- RN-01 (high quality value, medium feasibility): independent auditor can detect inconsistent or stale evidence without invoking the same verification implementation, but cannot establish authenticity if same principal can modify DB/logs/checkpoint and no trusted external anchor. Advisory first.
- RN-02 (high quality value, high effort): native runner is warranted for reliable process ownership, bounded streaming and explicit termination; Windows Job Objects, controller/worker isolation and macOS are already V2.1 roadmap issues. Native language is not containment.
- RN-03 (measured scale candidate): relevance and overlap complexity show significant synthetic cost. Reduce repeated closures, scans and pair checks first. Preserve conservative uncertainty and ordering; index broad patterns carefully.
- RN-04 (measured overhead candidate): cProfile observed 507 Git calls, repeated key_parts and evidence_key. Batch immutable committed tree operations and memoize per verified snapshot, not live mutable state or across policy versions.
- RN-05 (hypothesis, not reproduced defects): investigate possible shared Executor._parts across concurrent command use; revalidate zip of commands/run IDs should reject malformed unequal lengths; streamed redaction must cover chunk/newline boundaries and bytes vs characters; executable identity cache keyed by path/size/mtime needs explicit trust model. Do not reopen release QA based on these observations; independent synthetic reproductions and owner scope needed.
- RN-06 (avoid): rewriting SQLite, crypto, orchestration policy, CLI and UI would add regression and migration burden for unmeasured gain. sqlite3/hashlib already use native implementations.

## Existing independent QA evidence (historical, not newly executed)

| Workstream | Source report / audited scope | Relevance |
|---|---|---|
| QA01 | [ROUND-02](https://github.com/jenozu/master-harness-v2/blob/dd728332b8011679ddc755b28bdef5ded5675e1b/docs/reassessment/QA.01/ROUND-02/REPORT.md), audited 46401cfe21fbf53d2bcc75d903c04f2a755a6937 | Restricted PASS; signed owner approval/release gates; hardened isolation deferred; signed scope/restrictions not interpreted and reason unsigned as reported. Do not expand signed semantics silently. |
| QA02 | [ROUND-03](https://github.com/jenozu/master-harness-v2/blob/025d059404e3027cb3043375100224dca0032cd4/docs/reassessment/QA.02/ROUND-03/REPORT.md), audited 06679b7e783110e61f4ea65e2ddbaf8d6758497e | F2/F3 corrected uncertainty and effective TEMP/TMP/TMPDIR; policy 3 invalidates older policy evidence; mapped 36/11/25, unmapped all 36 run. Undeclared dependencies in apparently complete maps remain a limitation; QA02-N1 accounting caveat. |
| QA03 | [ROUND-02](https://github.com/jenozu/master-harness-v2/blob/8b90ea97a2aee9a1ab9eed0036b4dd207c50aac3/docs/reassessment/QA.03/ROUND-02/REPORT.md), audited 46401cfe21fbf53d2bcc75d903c04f2a755a6937 | 20 tests pass historically; live-worker/livelock, resource lifetimes, cancel/reap, migration placeholders, empty phases. QA03-R2-N01 state-signature tuple uses dict keys, nonblocking source observation. |
| QA04 | [REPORT](https://github.com/jenozu/master-harness-v2/blob/37552595640558d64c8c6464d3e944ba0a90502c/docs/reassessment/QA.04/REPORT.md), audited 06679b7e783110e61f4ea65e2ddbaf8d6758497e | Conditional integration assessment; release-policy remediation and final acceptance remain separate. |

Implementation release-preparation records at caf4c358 document unchanged source relative to 06679b7, 70 focused tests each on Python 3.10/3.13 (historical), a Linux Windows-rehearsal workflow (not Windows desktop), and run 52611214776 with required failure after macOS cancellation. No claim about latest CI conclusion or exact release acceptance. Restricted V2.0 allows cooperative trusted agents only; no hardened security claims, real Windows/provider/owner trial and exact hosted CI are gated separately. This study is not an acceptance decision and must not be used to merge PR #1.

## Research deliverables

- [Architecture and security](ARCHITECTURE_AND_SECURITY.md)
- [Benchmarks and reproducibility](BENCHMARKS.md)
- [Acceptance and roadmap](ACCEPTANCE_AND_ROADMAP.md)
- [Machine-readable baseline](evidence/benchmark-results.json), [profile](evidence/profile.txt)
