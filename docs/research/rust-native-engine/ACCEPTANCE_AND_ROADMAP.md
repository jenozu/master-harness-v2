# Acceptance criteria and staged roadmap (proposal, not authorization)

No implementation before separate approval. Preserve V2.0 release freeze, ongoing PR #1 and owner decision gates. Each stage has independent review, exact SHA, published evidence and an explicit stop/go. Benchmarks above are exploratory, not acceptance tests. All numeric thresholds below are proposed targets, not measured Rust outcomes.

| ID | Mandatory acceptance gate for candidate | Measurement |
|---|---|---|
| AC01 | 100% parity on agreed golden fixtures plus current regression suite; zero unexpected PASS, zero false evidence reuse, zero lost mandatory checks | Differential harness and independently derived expected outcomes, exact policy/checkpoint, malformed inputs |
| AC02 | 100% correct behavior on QA02 F2/F3 cases, dependency uncertainty, TEMP/TMP/TMPDIR overrides, exact tier, incompatible policy | Both mapped and unmapped; unknown means no unsafe reuse; explicit undeclared-map limit |
| AC03 | 100% detection of seeded contradictions (tampered log/hash, mismatched checkpoint, duplicate/missing run, stale signature/CI, wrong fence, truncated manifest); unknown/errors cannot authorize | Independent fixture truth table; false positives 0 on known-good cases; report unknown distinctly |
| AC04 | Auditor makes zero changes to source DB/worktrees, keys or project files; zero network access in offline mode, bounded parser input | Before/after hashes and permission-denial tests, syscall/OS audit where available; malicious paths and WAL snapshot consistency |
| AC05 | No release/approval bypass, no DB second writer; all concurrency, fencing, resource lifetime, recovery, phase ordering tests pass | Existing QA01/03/04 and regression + multiworker fault injection |
| AC06 | 100 repetitions per OS per crash/cancel/timeout case; zero surviving contained processes after confirmed termination, zero prematurely released reservations | Child/grandchild, escaped descendant, controller/runner death, PID reuse, denial; unknown keeps fenced claim and resources |
| AC07 | Proposed p95 cancellation initiation <= 250 ms on idle machine; cleanup <= 5 s after hard kill in supported bounded synthetic cases; uncertain cleanup explicitly reported, never falsely successful | Monotonic timing; measure OS process group/job, run ID; owner validates realistic time budget |
| AC08 | Zero secret canaries in logs/report/IPC diagnostics; bounded bytes and memory under 64 MiB per-stream synthetic flood with configured caps | Cross-boundary, invalid UTF-8, multiline, redaction tests, pipe stalls, cap accounting; report peak RSS and children |
| AC09 | Relative to best correct Python baseline, p95 >=20% faster on named targeted compute fixture and >=10% end-to-end faster on at least one representative workload OR explicit owner-approved documented quality-only justification | >=30 paired repetitions, matched execution counts, raw samples; no >5% median/p95 regression for normal six-component workload without explicit exception |
| AC10 | Platform-specific release matrix with Linux and Windows required, macOS verified before support claim; Python supported versions and native artifact target/ABI matrix | Actual Windows desktop owner/provider trial, CI per exact candidate SHA, real descendant cleanup and denied isolation; no simulation substitution |
| AC11 | 100% protocol rejection on invalid version, oversized/duplicate fields, unknown required capabilities, wrong IDs, corrupt artifacts; no silent downgrade/fallback | Fuzz and deterministic fixture tests, failure-mode review, signed/hash-pinned helper, trusted absolute paths |
| AC12 | Locked approved dependencies, SBOM/license review, no unaccepted known high/critical advisories, reproducible documented build and artifact provenance | Security audit of Rust and Python dependencies, build scripts, unsafe blocks, OS libraries; independent review and exception record |
| AC13 | Recovery and rollback verified: native opt-in disabled by default, previous supported Python baseline available only within existing authorized security mode; no automatic weaker fallback, no incompatible evidence reuse | Upgrade/downgrade/policy/binary mismatch and crash fixtures; preserve backups and claims |

Performance comparator includes existing native sqlite3/hashlib, Python optimization and IPC overhead. If pure workloads improve but real workflow does not, prefer Python. For quality-only native supervision, performance must be bounded and improvements in containment demonstrated; never trade security for speed. Proposed metrics/limits need owner agreement and actual platform capability review.

## Phases and handoffs

| Stage | Scope and deliverable | Dependencies / stop decision |
|---|---|---|
| R0 | This research only, documentation and raw synthetic baseline | No implementation until owner acceptance of V2.0 and a separate V2.1 research/implementation scope. Keep PR #1 untouched. |
| R1 | Approved Python-only benchmark harness and algorithm comparison, deterministic fixture seeds, per-function/p95 measurements; source changes only on separately authorized branch | AC01/02/09; if improved Python solves speed issue, no Rust calculation port |
| R2 | Independent read-only auditor specification, golden corpus, threat model and then opt-in standalone executable in separate approved implementation | AC01–05/08/11/12; report advisory only; no secret access/DB mutation; independent review |
| R3 | Optional native batch fingerprint/relevance/graph computation shadow mode; fallback only if policy-equivalent | AC01/02/09/11/12; compare standalone IPC to PyO3 only if indicated; mismatches block automatic decisions |
| R4 | Separate native process supervisor and isolation design; Windows Job Objects, Linux and macOS containment, bounded async/polling | Controller/worker enforcement and V2.1 prerequisites; AC05–08/10–13, real desktop trial |
| R5 | Independent verification of exact candidate SHA, regression/containment/benchmark matrix, packaging, rollout/rollback decision | Owner approval and separate PR; no default switch or merge without authorization |

Suggested ownership: implementation engineer, separate evidence/security reviewer, OS/Windows operator, owner for policy and launch decisions. No person assigned here. Review each stage and publish requirements traceability, raw evidence, failure list, exact SHA and residual limits. Keep build/v2 untouched until authorized release work completes.

Open owner decisions: (1) permit Rust toolchain/dependencies despite current standard-library mandate? (2) separate executable release/support and target architectures? (3) controller/worker trust boundary and privileges; supported Windows/macOS/Linux isolation mode? (4) audit snapshot format and trust anchor; who can export/sign? (5) confirm benchmarks and tolerances for typical project sizes; (6) select quality-first vs speed-first stage after R0, (7) exact policy/version transition and rollback policy. No choices were silently applied to production.
