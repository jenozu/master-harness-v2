# Master Harness V2 — Independent Comparative Audit

**Audit date:** 2026-12-18 (America/Toronto)  
**Scope:** Read-only, source-and-CI comparative audit; targeted local source-derived synthetic reproductions.  
**Disposition:** Neither candidate accepted. **Provisional canonical foundation: Candidate A with guarded component-level integration.**  
**Overall risk:** HIGH until release-blocking authorization, exact-checkpoint verification, recovery, and audit gaps are corrected.  
**Source status:** Connected authenticated GitHub repository reads succeeded, including private reference repository. The independent container had no outbound GitHub network/DNS; full repository checkouts were not cloned, installed or run.  
**No source repository mutations performed.** No provider invoked, no CI triggered, and no approvals granted.

## 1. Executive summary

**Candidate A (PR #1, `build/v2`) scores 69.75/100; Candidate B (PR #2, `build/manus-v2`) scores 27.25/100.** These are conservative engineering assessment scores, **not** acceptance or defect probabilities. A is considerably closer to the authoritative specification because it has a separate persisted state machine, transactional claims and file-scope locks, isolated worktrees, source-backed handoff checks, deterministic execution evidence, CI impact planning, real scheduler progression and a broader synthetic test suite. B implements a usable early skeleton with a normalized project/dependency schema, a small typed model layer and a clear AC-01–AC-25 traceability crosswalk, but it lacks mandatory safety and lifecycle gates.

**Do not merge either PR. Do not blindly merge the branches together.** Start a new owner-approved integration workstream *after* the coordinator freezes and revalidates pinned source SHAs. Use A's modules as the provisional base, port **only** a reviewed normalized persistence model and useful specification traceability/types from B, and redesign both implementations' weak security boundaries. In particular, A has incomplete post-verification Git/evidence rechecks; neither candidate enforces provider-level write restrictions or confirms required hosted CI and branch protection at final acceptance. B exposes unrestricted task-state changes and automatically frees expired claims without proving that their workers stopped.

There are no independently executed end-to-end or platform tests on either pinned full checkout in this audit. Candidate A has **existing CI evidence for a prior code-equivalent ancestor SHA**, not the exact pinned commit; Candidate B has **no matched hosted CI evidence**. Separate synthetic reproductions of selected source control paths were executed in the audit container, expressly **not** as original-repository tests.

## 2. Verified checkpoints and provenance

| Repository / item | Pinned SHA | Current observed head | Disposition |
|---|---|---|---|
| Original `jenozu/master-harness` | `9d52e9cfe8e63e5de023cb5836416d11ef638414` | Exact reference commit retrievable; repository private | Valid architectural baseline; untouched |
| Candidate A, `build/v2`, [PR #1](https://github.com/jenozu/master-harness-v2/pull/1) | `dc43d5e3ab86180b0f76a286b488c582b448ff4d` | Same SHA; PR open, draft, unmerged | Frozen comparison candidate |
| Candidate B, `build/manus-v2`, [PR #2](https://github.com/jenozu/master-harness-v2/pull/2) | `abc5708e210d46f4e2c0fc438250599a5f137a9d` | Same SHA; PR open, draft, unmerged | Frozen comparison candidate |
| V2 `main` (restored) | `1bfad70c6e06d21831828eb16520086f1c8f01d1` | Same SHA | Preserve unchanged |

- **A ancestry:** diverged from restored main: 10 commits ahead, 2 behind, merge base `6a5843f8468f2eedb1799ec7b48416602051171a`.
- **B ancestry:** 1 commit ahead of restored main, 0 behind. A-to-B comparison is diverged (B three commits ahead and ten behind A under GitHub compare), not a fast-forward. This is another reason not to simply merge.
- **A CI:** [run 50208513420](https://github.com/jenozu/master-harness-v2/actions/runs/50208513420), reported successful jobs on Ubuntu (`154846909884`), Windows (`154846910243`), and macOS (`154846910278`): 55 unittest cases executed per job on PR head `0fcdee0e03c9907b11122676a4a1526433a28f6b` in the synthetic merge checkout. GitHub comparison shows exactly **one later commit** to pinned A; its changes are docs/roadmap/handoff only (`ROADMAP.md`, `docs/ACCEPTANCE_TESTS.md`, `docs/LIMITATIONS.md`, `docs/STATE.md`, `docs/handoff.json`). Therefore the *code and test suite* at A's pinned SHA are file-equivalent to the CI-tested ancestor, but the *pinned SHA itself was not CI-checked*. The workflow run's check runs must not be represented as current-HEAD acceptance.
- **B CI:** No runs returned for pinned B under the queried commit's `pull_request` run list or the repository's `head_sha` run list; no matching hosted green result verified. Its PR states Python execution was blocked on its Windows machine. Its three pytest modules were inspected, but have not been run as an intact checkout here.
- **Original source:** reference commit's full recursive tree was inspected. Specifically read `docs/PLAN.md`, architecture/task-schema and reference coordination materials, including `reference/trading-coordination/Implementation Brief.md`, `Local Execution Harness Follow-up.md`, `CI Efficiency Implementation Brief.md`, and Master Completion Checklist. In the V2 repository, `master-harness-v2.md` (original comprehensive V2 assignment; 38 sections) is **the authoritative specification**. B's `MASTER_SPECIFICATION.md` adds a helpful derived AC-01–AC-25 crosswalk, not a waiver or replacement. B's `master-harness-v2.md` blob differs from A/main (largely newline presentation); each is checked against source content rather than assuming identical Git blob IDs.
- **Changes since pin:** None observed in current heads during the audit. Future changes must be assessed against these immutable SHAs, not branch labels.

Source links: [original reference tree](https://github.com/jenozu/master-harness/tree/9d52e9cfe8e63e5de023cb5836416d11ef638414); [authoritative V2 spec](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/master-harness-v2.md); [B acceptance crosswalk](https://github.com/jenozu/master-harness-v2/blob/abc5708e210d46f4e2c0fc438250599a5f137a9d/MASTER_SPECIFICATION.md).

## 3. Weighted comparison matrix

Raw scores are on **0–10** scale. Weighted contributions are `(raw / 10) × category weight`, summed to **100**. Unverified claims receive no automatic full marks. **Critical defects override score.**

| Category | Weight | A /10 | B /10 | A weighted | B weighted | Evidence-driven rationale |
|---|---:|---:|---:|---:|---:|---|
| Architecture & maintainability | 15% | 8.0 | 4.0 | 12.00 | 6.00 | A: `harness/{core,db,graph,state,scheduler,executor,adapters,gitops,ci,report}.py` layered; large monolithic `core.py` is debt. B: small coherent modules but crucial layers missing; store mixes concerns. |
| Security & authorization | 20% | 5.5 | 1.5 | 11.00 | 3.00 | A: trust hash, manifest checks, Git scope checks, owner-facing approvals; incomplete OS boundaries, final-SHA gating, remote restrictions. B: direct `task state`, `set_state`, command self-approval via API, no authorization enforcement. |
| Persistence & recovery | 15% | 7.5 | 4.5 | 11.25 | 6.75 | A: WAL, BEGIN IMMEDIATE, one migration, event hash chain, immutable result triggers, backup, reconciliation; PID-based restart uncertainties. B: WAL and normalized entities but no migration sequencing, append-only protection, backup, or safe expiry recovery. |
| Autonomous orchestration | 15% | 7.5 | 1.5 | 11.25 | 2.25 | A: `Scheduler.run/cycle/dispatch/collect`, deterministic parallel work, adapter dispatch. B: `refresh_ready`, `eligible`, `completion_ready` only. |
| Concurrency & conflict prevention | 10% | 7.0 | 2.5 | 7.00 | 2.50 | A: transactional claims, active/stale leases and scope locks, Git worktrees; lock and scheduler multi-process assumptions need hardening. B: atomic same-task claim, no overlap/resource/worktree reservation, unsafe lease reentry. |
| Verification & test quality | 10% | 6.5 | 2.0 | 6.50 | 2.00 | A: seven test files, 55 historical 3-OS CI passes, exact-ish evidence keys, tier planner; missing final-head CI, post-run SHA and some adversarial tests. B: three small test modules, no hosted results, weak handoff/acceptance checks. |
| Specification compliance | 10% | 7.0 | 3.0 | 7.00 | 3.00 | A: most modules/commands present; acknowledged gaps in §7,9,14,18,21,24,26,29. B: extensive spec restatement but major mandatory implementations absent. |
| Usability & portability | 5% | 7.5 | 3.5 | 3.75 | 1.75 | A: rich CLI, dashboard, OS launchers and examples; untested real agents/setup. B: basic CLI and PowerShell, lacks operational commands and dashboard. |
| **Total** | **100%** | | | **69.75/100** | **27.25/100** | **Both fail acceptance gates.** |

## 4. Requirement-by-requirement compliance matrix

Status: **S** source-confirmed substantial implementation (not necessarily passed acceptance); **P** partial; **I** implemented but not independently verified; **M** missing; **D** defective / unsafe. `A CI` refers solely to historical ancestor CI, not current pinned acceptance. The 25-row catalog is a traceable crosswalk to the original V2 sections, not a replacement for any detailed clauses.

| Original requirement / B catalog | A | B | Deficiency or evidence |
|---|---|---|---|
| AC-01 Original reference audit and accurate SHA | P | M | A `docs/REFERENCE_AUDIT.md`; B admits original private reference not inspected; reviewer now inspected reference. |
| AC-02 Existing-repo discovery, config, migrations, templates | P | P | A discovery/templates + one DB version; no schema upgrade migration test. B superficial discovery, schema version row without upgrades. |
| AC-03 Full task graph, typed dependencies, validation | S | D | A `graph.py` validates missing/cycles/kinds; B dependency type stored but `dependencies_satisfied` ignores it, `validate` always true. |
| AC-04 Atomic exclusive claims and stale-worker fencing | S | D | Both use BEGIN IMMEDIATE and active-claim uniqueness. B expires claim without liveness proof; its handoff validation doesn't require a live matching claim. |
| AC-05 File locks, worktree and resource ownership | P | M | A `core.lock_conflict`, `gitops.ensure_worktree`; no full authoritative isolation of external worker processes. B no scope locking/worktrees. |
| AC-06 Transactions, audited events, migration, backup, import | P | P | A has integrity/backup/import and one-version migration; B lacks upgrade/backup validated import and immutable history. |
| AC-07 Legal state transitions and actor authorization | S | D | A `state.move` checks table/role. B `StateStore.set_state` accepts any string; CLI exposes it. |
| AC-08 Approved command validation, execution constraints | P | D | A reviewed manifest and relative-path checks; no OS sandbox/strong authorization for network or privileged operations. B arbitrary command registration approval flag and cwd. |
| AC-09 Truthful evidence, logs and invalidation | P | P | A run rows, hash-stamped logs and keys but no post-run Git SHA recheck; B caller-supplied fingerprints and no immutable evidence enforcement. |
| AC-10 Independent concurrent scheduling and failures | S | P | A worker scheduler and independent streams; B only computes readiness. |
| AC-11 Full, exact-SHA, scoped handoffs | P | D | A validates Git HEAD/diffs/scope/claim generation, omits several asserted fields and evidence outcome checks; B checks task generation but not claim/SHAs/files/evidence consistency. |
| AC-12 Manual/mock and real provider-compatible adapters | P | P | A generic process/manual/mock tested with fake CLI; no real Claude/Codex verification. B mock abstract skeleton. |
| AC-13 Autonomous phase progression | S | M | A full cycle; B no agent dispatch/check-run loop. |
| AC-14 Verification tiers, independent review, hosted CI | P | M | A impact planner/review; no actual hosted required-check interrogation and no final SHA acceptance gate. B no planner. |
| AC-15 Approval queue and operational authorization | P | D | A persistent approvals with interactive CLI; identity relies on environment/TTY and executor doesn't gate all sensitive command flags. B schema only, no active approval enforcement. |
| AC-16 Secrets, paths, manifest/policy trust | P | D | A path resolution/env reduction/pattern redaction; not a sandbox, no hard prevention of remote push by agent. B raw stdout/stderr log capture, no redaction or safe path root. |
| AC-17 Complete CLI, launchers, exits, dry-run and doctor | P | P | A near-complete CLI. B `validate` stub, `doctor` reports WAL unconditionally, many commands omitted, exit semantics weak. |
| AC-18 Loopback dashboard and acceptance visibility | P | M | A lightweight dashboard; B absent. A passing evidence display incomplete. |
| AC-19 Metrics, budget and measured savings | P | M | A local measurable counters and budget caps; not real token/cost metrics. B not implemented. |
| AC-20 Full adversarial end-to-end synthetic pilot | P | M | A E2E tests and demo present, historical CI passes, some cases untested; B minimal modules. |
| AC-21 Full regression, OS/provider coverage and security | P | M | A ancestor CI 3 OS /55 tests but no pinned SHA/real agent; B no CI run verified. |
| AC-22 Comprehensive onboarding and migration docs | P | P | A many detailed docs/examples, migration converter absent. B has files but generally concise/unimplemented promises. |
| AC-23 Safe local-first fallback, explicit remote authorization | P | M | A local engine and manual route; no wired authorized remote CI fallback. B none. |
| AC-24 Substantive progress enforcement | P | M | A context limits/budgets/retry protections, no semantic detection of planning-only/stalled outputs. B none. |
| AC-25 Source history, publication restrictions, checkpoint safety | P | D | Neither implementation performs owner-authorized remote publication controls. B PR acknowledges accidental direct push; current restored main safe. |

**Original §26 cross-repository integration** and **§33 measurement** remain mandatory even where folded into the crosswalk. A's cross-repo worktrees and integration test are partial; explicit shared-contract version registry, true hosted parity, and integrated final acceptance are not proven. B's `examples/multi-repository.json` is not an implementation.

### Detailed original-section residuals not silently waived

- §7: resource estimates and task continuation checkpoint metadata missing/partial in A; B stores fewer task attributes.
- §9–10: per-command resource class, network permission enforcement, verification method, robust child-process cancellation and strict manifest provenance incomplete.
- §§11–13: fencing needs same-worktree old-worker quiescence, locks for branches/shared resources, explicit integration contract and independent verification; none may be waived by a green unit test.
- §14: migrations beyond initial schema, validated import/export, version/backup restoration and persistent project/repository/phase definitions incomplete.
- §§16,18–19: handoff schema should include all mandatory fields; real/manual provider switching must use persisted state only and never fabricate usage; automatic continuation of oversized assignments absent.
- §§20–24: observable utilization/throughput, component-impact plan explanations including omission reasons, exact hosted CI with branch-protection status, owner identity and approval restrictions incomplete.
- §§25–29: prevent sensitive subprocess operations by capability boundary, policy-signed final checkpoints, stable offline recovery, fully visible evidence in owner UI.
- §§30–37: full documentation templates, performance comparison, Windows launchers in realistic conditions, actual 3-OS testing, synthetic pilot and release evidence are not complete at pinned release checkpoint.

## 5. Findings — critical security, authorization and integrity

Each item has a **unique ID**, severity, affected candidate, source evidence, a safe reproduction recipe or source-control-path reasoning, correction and deterministic acceptance test. **No live exploitation was performed.**

### SEC-01 — Unrestricted task completion via public CLI (CRITICAL, B)

**Evidence:** [B `harness/cli.py` lines 23–28, 58–63](https://github.com/jenozu/master-harness-v2/blob/abc5708e210d46f4e2c0fc438250599a5f137a9d/harness/cli.py#L23-L63), [B `harness/store.py` lines 116–119](https://github.com/jenozu/master-harness-v2/blob/abc5708e210d46f4e2c0fc438250599a5f137a9d/harness/store.py#L116-L119). `task state T COMPLETED` forwards an arbitrary string to an unchecked UPDATE. **Reproduction:** On disposable DB, create a PLANNED task, set COMPLETED; no evidence or approval required. **Correction:** remove raw CLI state mutation; actor-specific state machine, proof-aware transitions and signed owner approval for exceptional transitions. **Acceptance:** PLANNED→COMPLETED, RUNNING→ACCEPTED and agent→approval all refused without touching state.

### SEC-02 — Command approval is a caller-provided Boolean (CRITICAL, B)

**Evidence:** [B `harness/executor.py` lines 24–38](https://github.com/jenozu/master-harness-v2/blob/abc5708e210d46f4e2c0fc438250599a5f137a9d/harness/executor.py#L24-L38). `CommandRegistry.register(spec, approved=True)` writes `INSERT OR REPLACE` without authenticated approver, immutable authorization history or trusted manifest; existing IDs can be replaced. **Reproduction:** In a disposable DB, replace unapproved `x` with different argv and `approved=1`, then the `LocalExecutor.run` path permits it. **Correction:** trusted control checkout manifests; immutable reviewed definition hashes, approval token linked to policy/checkpoint, reauthorization on change, no agent-accessible registration. **Acceptance:** mutation of any command field invalidates authorization; worker cannot register or approve commands.

### SEC-03 — Command capabilities are not OS permission boundaries (HIGH, A and B)

**Evidence:** A [`harness/config.py` `command_problems`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/config.py#L35-L59), A [`harness/executor.py` `run/_spawn`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/executor.py#L123-L230), B [`LocalExecutor`](https://github.com/jenozu/master-harness-v2/blob/abc5708e210d46f4e2c0fc438250599a5f137a9d/harness/executor.py#L40-L91). A's `network`, `requires_credentials`, `modifies_files` are metadata, not capability enforcement. Both execute code with the local user's rights; an agent can potentially run git, use existing credential helpers and push main despite instructions. **Reproduction:** Only in a disposable uncredentialed local repo, register a test script that attempts prohibited network/git operations; policy metadata alone does not constrain the subprocess. **Correction:** privilege-separated runner accounts, sanitized credential helper/env, explicit operation-specific approval, repository remote restrictions, no production credentials in test executor. Document where OS sandboxing is unsupported and fail closed for high-risk operations. **Acceptance:** fixture worker denied push-to-main and network/credential access when not authorized; no real network operations.

### SEC-04 — Human approval identity is not strongly authenticated (HIGH, A; CRITICAL absence in B)

**Evidence:** A [`Harness._refuse_agent`, `decide`, `authorized`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/core.py#L44-L56), [A core lines 622–666](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/core.py#L622-L666); [A CLI `confirm`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/cli.py#L26-L36). Env `HARNESS_AGENT_ID` and TTY confirmation are convenience guards, not durable human identity authentication. A `authorized` checks preauthorization by `operation`,`target` and expiry but no checkpoint in preauthorization. B has approval table but no approval workflow. **Reproduction:** Controlled local process running under owner identity may unset env and invoke owner CLI; do not perform on an actual user session. **Correction:** clearly separate trusted owner-control interface from untrusted agent environment, least privilege, signed or externally verified approvals where consequential, exact scope and SHA. **Acceptance:** untrusted worker cannot issue approval even after deleting an env variable; expired/revoked/mismatched SHA approvals fail.

### SEC-05 — Secrets may leak into process output and AI logs (HIGH, A and B)

**Evidence:** A pattern-based [`redact` and `_pump`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/executor.py#L20-L115) protect some values, but [`ProcessAdapter.submit`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/adapters.py#L132-L148) streams raw process output directly to disk. B [`executor.py` lines 47–89](https://github.com/jenozu/master-harness-v2/blob/abc5708e210d46f4e2c0fc438250599a5f137a9d/harness/executor.py#L47-L89) writes raw stdout and stderr with no redaction. **Reproduction:** Dummy `TEST_SECRET_...` output in a disposable fixture; inspect local logs (no real tokens). **Correction:** common streaming redaction, secret scanning before persistence, high-risk logs opt-in with restrictive permissions, no secrets in argv/packet/evidence; agents isolated from credentials. **Acceptance:** synthetic secrets cannot appear in stdout/stderr, adapter logs, JSON reports, or exported handoffs.

### SEC-06 — Hosted checks and branch protection are not acceptance gates (CRITICAL, A and B)

**Evidence:** A [`core.verify` and `accept`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/core.py#L533-L619) only use local checks and configured task approvals; A [`ci.plan`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/ci.py) reports hosted check names without querying status. B has neither. A `docs/LIMITATIONS.md` says hosted CI reads and branch protection are not built. **Reproduction:** Synthetic task declares required hosted check but only passes local command; A's `accept` logic has no current required-hosted-check query. **Correction:** separate *local VERIFIED* from *integration RELEASE_ELIGIBLE*; query all required GitHub check runs/statuses and check suites against exact SHA with trusted ruleset snapshot; missing/skip/cancel/pending fail closed. **Acceptance:** one missing/skipped required job, mismatched SHA, or ruleset unknown prohibits release even if every local test passed.

### SEC-07 — Changed trusted test/runtime script can give false green (HIGH, A; analogous B)

**Evidence:** A [`Executor.run`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/executor.py#L123-L151) checks `pinned_files` **only when explicitly configured**; otherwise commands can execute agent-authored scripts/tests. This is intrinsic to software testing but is unsafe as independent proof where safety-critical test files can be rewritten by the subject. **Reproduction:** Synthetic candidate rewrites its own verification script to exit 0; run against unpinned working tree. **Correction:** protect verifier harness and baseline safety test suite in independent trusted checkout; pin verification definitions and safety-critical scripts; review changes to tests with appropriate independent checks. **Acceptance:** a candidate cannot weaken or replace required trusted safety tests and be accepted solely through the weakened test.

## 6. Findings — correctness, reliability and recovery

### COR-01 — Final Git SHA not rechecked after local checks (CRITICAL, A)

**Evidence:** [A `core.verify` lines 533–579](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/core.py#L533-L579) verifies worktree HEAD **before** `run_checks`, then moves state to VERIFIED without a post-check HEAD comparison. [`core.accept`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/core.py#L598-L620) doesn't compare actual HEAD/evidence again, and `reconcile()` can auto-accept previously VERIFIED tasks. **Reproduction:** In disposable Git fixture, run a trusted test command that creates a new commit and exits 0 while the `verify` task runs; test evidence was keyed to the old checkpoint while real HEAD moved. **Correction:** freeze immutable source tree; post-run recheck all HEADs, dirty state, config/toolchain/evidence keys and exact check suite; atomically bind resulting VERIFIED and ACCEPTED records to immutable checkpoint digests. **Acceptance:** in-check commit or post-verify HEAD mutation invalidates acceptance; stale VERIFIED state on restart remains blocked pending re-verification.

### COR-02 — Lease expiration can reassign a still-live worker (CRITICAL, B)

**Evidence:** [B `store.recover_expired` lines 153–162](https://github.com/jenozu/master-harness-v2/blob/abc5708e210d46f4e2c0fc438250599a5f137a9d/harness/store.py#L153-L162) deactivates expired claim without checking worker; [B `scheduler.refresh_ready` lines 11–19](https://github.com/jenozu/master-harness-v2/blob/abc5708e210d46f4e2c0fc438250599a5f137a9d/harness/scheduler.py#L11-L19) promotes INTERRUPTED→READY. **Reproduction:** Claim with negative TTL while simulated worker remains alive; recover then refresh; task becomes READY. **Correction:** quarantine stale claim and worktree until explicit heartbeat/process termination proof or owner-confirmed stop; generation fencing for all writes and publication; never share a live worktree. **Acceptance:** expired but live worker prevents reassignment; stale handoff rejected after verified stop and new generation.

### COR-03 — Handoff generation isn't sufficient proof of identity (HIGH, B; MEDIUM schema gap in A)

**Evidence:** [B `handoff.validate_handoff` lines 15–34](https://github.com/jenozu/master-harness-v2/blob/abc5708e210d46f4e2c0fc438250599a5f137a9d/harness/handoff.py#L15-L34) checks task ID/project, generation, evidence existence and simple path traversal. It doesn't query active claim ID/agent/session, validate branch/worktree/starting commit, compare actual Git changed files, or bind evidence to head/result. A [`core._validate`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/core.py#L428-L482) is much stronger, but `HANDOFF_REQUIRED` omits `phase_id`, `worktree`, tests/outcomes and several required fields; `phase_id` and submitted `worktree` are not checked, and evidence ID matching doesn't require PASSED/intact logs. **Reproduction:** For B use valid task generation but unrelated agent, no active claim, forged head SHA and existing unrelated evidence ID. **Correction:** immutable claim ID + generation + agent/session, exact Git refs and diff/scope, evidence IDs with command/outcome/hash/context; complete typed schema. **Acceptance:** mismatched agent/worktree, stale/no claim, wrong head or failed evidence all refused and rejection logged.

### COR-04 — Dependency type and graph validation ineffective (HIGH, B)

**Evidence:** [B `store.dependencies_satisfied`](https://github.com/jenozu/master-harness-v2/blob/abc5708e210d46f4e2c0fc438250599a5f137a9d/harness/store.py#L100-L115) always checks states VERIFIED/ACCEPTED/COMPLETED independent of `dependency_type`; [B CLI `validate`](https://github.com/jenozu/master-harness-v2/blob/abc5708e210d46f4e2c0fc438250599a5f137a9d/harness/cli.py#L34-L43) prints `{"valid": true}` without graph checks. **Reproduction:** Create A→B `accepted` edge; put A=VERIFIED; B eligible; graph with A↔B cycles and CLI validates success. **Correction:** graph validator with typed implemented/verified/accepted/integration dependencies; reject dangling/cyclic edges. **Acceptance:** typed-edge thresholds and cycle/missing-dependency fixtures.

### COR-05 — Atomic same-task claim but no cross-task ownership (HIGH, B)

**Evidence:** [B `StateStore.claim`](https://github.com/jenozu/master-harness-v2/blob/abc5708e210d46f4e2c0fc438250599a5f137a9d/harness/store.py#L121-L135) checks only task readiness/dependencies; arbitrary caller-provided repository/branch/worktree, with unique index on task ID alone. **Reproduction:** Two independent tasks with identical worktree and conflicting file scopes can both be claimed. **Correction:** normalized worktree/branch reservations, path glob conflict locks and shared-resource locks in same transaction as claim. **Acceptance:** same worktree/branch/shared-file cannot be concurrently assigned; disjoint worktrees and scopes can.

### COR-06 — A's process-liveness and worktree recovery require hardening (HIGH, A)

**Evidence:** [A `core.reconcile` and `recover`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/core.py#L303-L363), [A `gitops.ensure_worktree`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/gitops.py#L61-L86). Process ID may be reused, scheduler owners aren't process-start-time fenced; `ensure_worktree` reuses an existing branch/worktree but doesn't ensure its HEAD matches reserved expected baseline. A keeps stale claims on expiration (good) but cross-process worktree add lock is only in-process Python threading lock. **Reproduction:** Disposable fixture simulate reused PID and a preexisting worktree on the correct branch at wrong head; claim resume may reuse it. **Correction:** generation/lease owner UUID and process start identity, OS-capable worktree lock and Git HEAD validation, explicit quarantine/decision for mismatched worktree. **Acceptance:** PID reuse and concurrent scheduler/process worktree fixture must not reassign or silently accept wrong HEAD.

### COR-07 — No robust artifact/CI evidence provenance for final acceptance (HIGH, A; CRITICAL, B)

**Evidence:** A [`executor.evidence_key/reusable/logs_intact`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/executor.py#L65-L88), [A lines 248–267](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/executor.py#L248-L267); hash validation only for local logs and relevant inputs. `ci.plan` lists a prior evidence run by key but doesn't independently validate logs there. B's `LocalExecutor.run(input_fingerprint="")` accepts a caller-chosen string, records a hash but doesn't check source SHA or hashes on reuse (no reuse implemented). **Reproduction:** Modify synthetic Git head or stdout log after a successful run and call planner; require revalidation of evidence before any reuse/acceptance. **Correction:** central EvidenceValidator with environment and exact tree/commit/config/fixture/lockfile/check ID/baseline and log hashes, immutable history, source/hosted provenance and mandatory skipped-check logic. **Acceptance:** corruption, missing artifacts, source revision change and wrong run/job SHA fail closed.

### COR-08 — Incomplete persistent entities and migration chain (MEDIUM, A and B)

**Evidence:** [A `db.MIGRATIONS`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/db.py#L10-L55) holds core rows, but phases/repositories/typed edges mostly live in manifest and are not separately durable FK tables; only one schema version is present. [B `SCHEMA`](https://github.com/jenozu/master-harness-v2/blob/abc5708e210d46f4e2c0fc438250599a5f137a9d/harness/store.py#L17-L57) normalizes projects/dependencies but `schema_version` is just inserted and never migrated, audit history not immutable. **Reproduction:** Create older schema fixture, upgrade, crash midway; no proven migration. **Correction:** A migration versions 2+, normalized reference snapshots with immutable manifest hash, rollback backups and integrity/foreign key tests. **Acceptance:** old-version→new-version migration, idempotent restart, corruption detection, failed migration rollback and backup restore.

### COR-09 — Multi-repo integrated acceptance and contracts incomplete (HIGH, A; MISSING B)

**Evidence:** [A `checkpoints_for`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/core.py#L485-L503) and [A integration tests](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/tests/test_ci_multirepo_cli.py) cover basic cross-repo worktrees, but not full shared-contract version snapshots, owner approval per repository or hosted checks for the combined matrix. B has example config only. **Reproduction:** Two individually green SHAs with incompatible API contract fixture must fail combined acceptance. **Correction:** explicit multi-repo checkpoint set with compatible contracts and integration-only tasks; independent combined checks. **Acceptance:** incompatible version/one-advanced-repo pin never RELEASE_ELIGIBLE.

### COR-10 — CI planner may under-classify cumulative acceptance scope (HIGH, A)

**Evidence:** [A `ci.plan`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/ci.py#L22-L112) uses a passed `base`→`head` diff; a caller can supply only the previous fix commit rather than integration base when planning, and docs-only path can select limited checks. Final tier 4 selects all declared mandatory commands, but no enforced cumulative baseline/ruleset or hosted checks at release. **Reproduction:** Large PR followed by documentation-only fix; demonstrate focused development plan must not replace cumulative release plan. **Correction:** distinct integration baseline vs incremental diff, authoritative full release applicability, explicit reasons for each omitted/required check and cross-platform run list. **Acceptance:** narrow last-commit plan cannot certify full PR; broad/security changes force conservative checks.

### COR-11 — Crash/run-state and observed process risks (MEDIUM, A and B)

**Evidence:** A [`reconcile_runs`](https://github.com/jenozu/master-harness-v2/blob/dc43d5e3ab86180b0f76a286b488c582b448ff4d/harness/executor.py#L281-L292) marks unfinished runs INTERRUPTED when runner PID gone; no proof orphan child/grandchild has stopped. B captures execution only after `subprocess.run` finishes, so shutdown can lose attempt record entirely. **Reproduction:** Kill coordinator while child continues in local disposable project and inspect orphan/SQLite behavior. **Correction:** persist attempt before spawning, unique worker/process-group identity, terminate only owned process group, on restart quarantine orphans until confirmed stopped, never infer success. **Acceptance:** forced kill during execution cannot produce PASS or duplicate side effects, while prior independent valid runs remain reusable.

## 7. Independent verification and adversarial scenario coverage

### Verification classification

| Evidence | Classification | Outcome and limitations |
|---|---|---|
| Branch heads, PR metadata, original commit, tree listings, file contents | **Independently verified through authenticated GitHub read operations** | All pinned SHAs and unmerged/draft status match. |
| A historical workflow [50208513420](https://github.com/jenozu/master-harness-v2/actions/runs/50208513420) and three job logs | **Verified through existing CI evidence** | 55 tests each, three OS, at `0fcdee0` PR merge; subsequent pinned commit changed only docs. Not exact pinned run. |
| B commit workflow checks | **Verified absence within queried scopes**, not universal proof of no CI anywhere | No `pull_request`/head_sha runs matched; no acceptance CI evidence. |
| A `db`, `core`, `state`, `graph`, `executor`, `scheduler`, `gitops`, `adapters`, `ci`, `cli`, tests | **Source inspection** | Substantial implementation; identified gates/races; no full local checkout tests. |
| B `store`, `executor`, `scheduler`, `handoff`, `models`, `adapters`, `cli`, tests | **Source inspection** | Partial foundation; critical bypass paths visible. |
| Local `/mnt/data/audit_synthetic/reproductions.py` | **Independently executed source-derived synthetic reproduction** | Five miniature demonstrations reproduced source control flow. **Not original package execution or end-to-end validation.** |
| Original full pinned A/B tests on this audit host | **Not executed** | No GitHub clone/network mount; no paid/external provider activation permitted. |
| Windows/macOS real install/launchers, actual Claude/Codex | **Unverified** | A has historical GitHub `unittest` three-OS evidence, not end-user/provider trial. |

**Local synthetic reproduction output (5/5 observed):**

```
DEMONSTRATED | B: PLANNED -> COMPLETED direct transition accepted
DEMONSTRATED | B: expired lease released and task READY despite live-worker fixture
DEMONSTRATED | B: unapproved command replaced by an approved arbitrary definition
DEMONSTRATED | B: generation match possible with no live claim (validator lacks active claim check)
DEMONSTRATED | A: pre-check-only gate permits VERIFIED after simulated in-check HEAD movement
Confirmed source-logic reproductions: 5/5
```

**Limits:** The isolated repro uses selected recreated/extracted control paths and SQLite fixtures. It establishes the risk logic, not a claim that the original CLI was run, that the full repository would reproduce without additional constraints, or that exploits occurred. Source links above independently support the control-flow statements. Corrected release must add regressions in actual candidate source tests.

### Adversarial scenario disposition

| Scenario | A | B | Required new regression |
|---|---|---|---|
| Two agents claim one task | Supported; A six-process test historically green | Basic same-store thread test only | Process-level race N=20, different DB connections; 1 winner. |
| Overlapping file modifications | Transactional lock and review scopes; process isolation needs verification | No cross-task lock | Two tasks same path/worktree/branch conflict; 0 concurrent writes. |
| Agent crashes holding lease | Conservative stale flag, recovery path | Unsafe immediate lease expiry | Kill worker/orphan, quarantine until stopped. |
| Stale agent completes reassigned work | Generation + claim in A `submit` | Generation-only validation | Reject old ID/session/generation and nonexistent active claim. |
| Shutdown during command | A pre-records RUNNING, later INTERRUPTED | B records only on finish | Kill -9/power-loss simulation, no PASS/orphan. |
| Failure with unrelated eligible work | A scheduler supports | B manual readiness only | Failing task A must not block independent task C. |
| Repo SHA changes after verification | **Gap:** acceptance lacks post-run/post-verify pin | No meaningful verification | Mutate HEAD after check; release blocked. |
| Corrupt/outdated evidence | A hashes logs for reuse, incomplete full-provenance checks | Weak, caller input fingerprint | Tamper stdout, source SHA, lockfile and check hash; refuse. |
| Malicious/unapproved manifest | A trust hash + basic filters, no strong script isolation | Boolean self-approval | Changed argv/env/cwd/script hash invalidates authorization. |
| Attempt to bypass human approval | TTY/env-only identity weakness | No gate | Restricted action fails when non-owner agent tries. |
| Missing mandatory hosted CI | Not read | Not read | Inject missing/skipped GitHub checks; release blocked. |
| Conflicting Git branches | A worktree branch check but no robust race lock | Caller-provided arbitrary branch | Repeated branch/worktree collision and head mismatch fail. |
| Exhausted AI limits | A usage-limit simulation/recovery | Adapter skeleton | Controlled fake CLI failure, preserved files; next provider resumes. |
| Cross-provider persisted-state continuation | A manual/process packet foundation | B mock-only skeleton | Restart with no memory; mock Claude→mock Codex complete. |
| Agent directly pushes to main | Instructions only; no OS enforcement | No enforcement | Uncredentialed remote/reject hook prohibits main push. |
| Resume without repeating valid work | A evidence reuse, exactness gaps | No cache | Two independent completed checks reused; changed input reruns only affected. |

## 8. Strengths and weaknesses

### Candidate A — retain as working foundation

**Retain concept and most source after fixes:** `db.py` transactional store/event chain; `state.py` transitions; `graph.py` typed graph; `core.py` claims/handoff/approval workflow; `scheduler.py` progression and usage limits; `executor.py` local execution/logs/evidence; `gitops.py` worktrees and actual changed file verification; `ci.py` conservative impact planning; `adapters.py` manual/mock/process contract; `context.py`, `report.py`, `dashboard.py`, `discover.py`, broad CLI and detailed fixtures/examples. Historical CI shows test execution on three hosted platforms on a prior code-equivalent checkpoint.

**Weaknesses:** overly large `core.py` (~707 lines) with tight coupling; no strong OS permission boundary for agent processes; post-run Git/evidence stale acceptance; no live required hosted check and branch protection verification; owner approval identity weak; model fields incomplete; migrations unexercised; process-/machine-level recovery edge cases; no real provider trial; some docs overstate coverage relative to source.

### Candidate B — retain **ideas and selected small components only**

**Valuable:** relational `projects` and `dependencies` structure; explicit `schema_version` concept; dataclass-style `CommandSpec`, `ExecutionResult`, `Handoff`; straightforward CLI UX patterns; readable `MASTER_SPECIFICATION.md` with traceability crosswalk and explicit conservative owner decisions; clean read-only examples. These are useful integration inputs, **not** evidence of comprehensive implementation.

**Weaknesses:** absence of enforceable state machine/approval workflow; unsafe direct CLI mutation, command registry self-approval; no real worktree/resource lock system; invalid graph validation; handoff inadequately bound; no autonomous scheduler/provider orchestration; no CI planner/dashboard/exact Git evidence; no secure log redaction; no migrations/backups; tests insufficient; no independently verified final CI. Do **not** import B's `cli.py`, `store.py`, `executor.py`, `handoff.py` wholesale.

## 9. File-level integration map

**Integration policy:** new isolated branch/worktree created by coordinator only when authorized, based on restored `main` and an explicitly chosen A source snapshot. Preserve B as immutable source/reference. No blanket cherry-pick or merge. Assign each destination file to **one** owner until its PR passes acceptance; cross-cutting changes occur as serialized integration tasks.

| Destination / component | Source | Operation | Why / dependencies | Risk and required verification |
|---|---|---|---|---|
| `harness/db.py` | A + design from B `harness/store.py` | **Keep A; extend** normalized project/repo/phase/dependency tables and migrations | A locks/events/immutability far stronger; B normalized FK model useful | Schema migration, backup restore, concurrency and integrity; owned by `MH2-R01` only. |
| `harness/state.py` | A | **Keep/harden** | Explicit actor transitions | Check illegal transitions and approval gates; `MH2-R02`. |
| `harness/graph.py`, `harness/config.py` | A | **Keep/harden** | Valid typed DAG and trusted config; use B schema ideas where complete | Overlap, missing refs, accepted thresholds, task fields; `MH2-R02`. |
| `harness/core.py` | A | **Retain then split/redesign** security/claim/handoff/approval/checkpoint services | Greatest feature coverage; requires state and DB contracts | Exact SHA race, stale generation, role authorization, hosted gate; `MH2-R03`, `R04`, `R05` serialized. |
| `harness/executor.py` | A | **Keep/harden** local engine | Pre-recorded runs, streaming logs, evidence reuse | Trust pin, post-run SHA, secrets, OS process group and resource gate; `MH2-R06`. |
| `harness/gitops.py` | A | **Keep/harden** isolation | Actual Git diff, worktrees, clean status | Wrong-head resume, concurrent `git worktree`, remote/main prevention; `MH2-R07`. |
| `harness/scheduler.py` | A | **Keep/harden** | Existing autonomous cycle | Worker lease/orphan/usage-limit crash; `MH2-R08`. |
| `harness/ci.py` | A | **Keep planner; add verifier module** | Scoped test selection | Cumulative diff, required hosted checks and SHA, branch ruleset unknown; `MH2-R09`. |
| `harness/adapters.py`, `harness/context.py` | A + B typed adapter packet idea | **Keep A; strengthen contract** | manual/mock/process and context sizing | No paid APIs; test mock provider restart, payload paths and secret handling; `MH2-R10`. |
| `harness/models.py` (new reviewed file) | Selected B `harness/models.py` | **Adapt only typed dataclasses/enums** | Typed handoffs/commands can reduce errors | Must include A's additional contract fields, avoid breaking DB serialization; `MH2-R03`. |
| `harness/cli.py`, `harness/dashboard.py`, `harness/report.py` | A | **Keep and improve** | Broader owner control, evidence UI and metrics | Strict CLI exit/safe permissions; dashboard loopback; `MH2-R11`. |
| `harness/discover.py` and `examples/` | A; curate B examples | **Keep A; selective documentation-only import** | More complete inventory/config templates | Onboarding test across Python/Node/multi-repo; `MH2-R11`. |
| `tests/` | A; *reexpress* B tests with regressions | **Keep A suite, add independent adversarial tests** | Historical 55 tests cover more; B's assertions can add clarity | Actual pinned integrated checkout across OS plus security fixtures; `MH2-R12`. |
| `master-harness-v2.md` | Restored main / A | **Preserve verbatim authoritative copy** | Original requirement precedence | No silent spec edits or weakening. |
| `MASTER_SPECIFICATION.md` or `docs/REQUIREMENT_TRACEABILITY.md` | B | **Import as non-authoritative crosswalk after reconciliation** | AC-01–25 table useful as coverage tracker | Require clause-level references to original §1–38; `MH2-R00`. |
| `.github/workflows/test.yml` | A | **Preserve with safety hardening** | Three-platform CI and conservative policy | Stable required aggregate on docs-only PR, action pinning, least privilege; `MH2-R09`. |
| B `harness/cli.py`, `store.py`, `executor.py`, `handoff.py`, `scheduler.py` | B | **Discard as production replacements** | Direct security defects/incomplete lifecycle | Preserve historical branch; no wholesale code promotion. |

**Integration order:** authorization/requirements crosswalk → persistent schema and state model → command/policy confinement + Git isolation → handoff/verification exactness → scheduler recovery and provider portability → hosted CI acceptance → owner UX and final E2E. Create separate reviewed PRs per ownership group; use a single integrator to edit shared interfaces/fixtures after upstream APIs freeze.

## 10. Prioritized remediation and integration roadmap

**Severities:** P0 = release blocker / critical; P1 = must finish before general release; P2 = useful future enhancement. All listed P0/P1 must pass in actual integrated source before acceptance. Complexity `S/M/L/XL` is comparative engineering complexity, not a time promise. Each task has exclusive ownership; no concurrent edits to same files. These are **proposed** assignments, not activated agents.

| Task ID | Priority / severity | Depends on | Exclusive file ownership | Complexity / parallelization | Deterministic acceptance and decision |
|---|---|---|---|---|---|
| MH2-R00 Requirements & trust register | P0/HIGH | none | `docs/REQUIREMENT_TRACEABILITY.md`, `docs/DECISION_REGISTER.md` | M; parallel with source-independent R12 fixture design | Every original §1–38 clause mapped; owner approves baseline and permitted work. |
| MH2-R01 Schema/migrations | P0/HIGH | R00 | `harness/db.py`, `harness/migrations/**`, `tests/test_migrations.py` | L; parallel with R07 | Forward migration + rollback on failure, foreign keys, integrity, backup/restore, 2-process write isolation. |
| MH2-R02 Graph/task transitions | P0/HIGH | R00, schema API agreement R01 | `harness/state.py`, `harness/graph.py`, `harness/config.py`, `tests/test_graph_auth.py` | M; parallel with R06 after contract freeze | Reject illegal transitions, typed dep wrong states and cycles; retain old test behavior. |
| MH2-R03 Handoff claim fencing + typed model | P0/CRITICAL | R01,R02 | `harness/models.py`, `harness/handoff_service.py`, `tests/test_handoff_adversarial.py` | L; parallel with R09 independent CI query work | Wrong claim/agent/session/generation/SHA/path/evidence rejected; owner must accept schema version contract. |
| MH2-R04 Exact-SHA verification/release gate | P0/CRITICAL | R03,R06,R09 | `harness/verification.py`, `harness/acceptance.py`, `tests/test_exact_sha_gate.py` | XL; serialize with R05 final core integration | Concurrent HEAD mutation, missing hosted check and incomplete approvals all block release; no stale acceptance on restart. |
| MH2-R05 Core integration/refactor | P0/HIGH | R01–R04,R06–R09 | `harness/core.py`, `tests/test_core_integrated.py` | XL; one owner; no parallel core modifications | Existing 55 tests plus new claim/verify/approval suites green with stable APIs. |
| MH2-R06 Local execution authorization/log redaction | P0/CRITICAL | R00, policy contract R02 | `harness/executor.py`, `tests/test_executor_security.py` | L; parallel with R07,R09 | Tampered manifest, untrusted script, dummy secret, timeout process tree and no-network tests refused/safe. Owner chooses supported OS isolation policy. |
| MH2-R07 Worktree and remote/main protection | P0/HIGH | R00 | `harness/gitops.py`, `tests/test_worktree_isolation.py` | L; parallel with R01,R06 | Two OS processes cannot share same worktree; wrong HEAD quarantined; local test push-to-main blocked. |
| MH2-R08 Scheduler/recovery | P0/HIGH | R03,R05,R06,R07 | `harness/scheduler.py`, `tests/test_recovery_integration.py` | L; after core | Crash, PID reuse, lease expiry, orphan child, provider outage and independent progress pass. |
| MH2-R09 CI ruleset and evidence verifier | P0/CRITICAL | R00, R06 interface | `harness/ci.py`, `harness/hosted_ci.py`, `.github/workflows/test.yml`, `tests/test_ci_gate.py` | XL; parallel with R03 then integrated by R04 | Mock GitHub checks for current SHA and rulesets; missing/skipped/failed blocks; narrow incremental check not release. Owner approves required check names/ruleset policy. |
| MH2-R10 Provider state portability | P1/HIGH | R03,R05,R08 | `harness/adapters.py`, `harness/context.py`, `tests/test_provider_resume.py` | M; parallel with R11 after API freeze | Mock provider A exhausts quota, new provider resumes solely from SQLite/handoff with no repeat. No live API/cost. |
| MH2-R11 CLI/dashboard/onboarding | P1/MEDIUM | R04,R05,R09 | `harness/cli.py`, `harness/dashboard.py`, `harness/report.py`, `harness/discover.py`, `examples/**`, `docs/GETTING_STARTED.md` | L; parallel with R10 | CLI structured exits, required-approval display, loopback status, Python/Node/multi repo setup with spaces. |
| MH2-R12 Independent full suite and pilot evidence | P0/HIGH | all P0/P1 remediation | `tests/acceptance/**`, `docs/INDEPENDENT_VERIFICATION.md` | XL; fixture design can start early but final test after all fixes | Actual integrated exact-SHA Windows/Linux/macOS hosted tests, concurrency stress, interrupted process, E2E, CI/ruleset, secret scan, release aggregate. Independent verifier and owner sign-off separate. |
| MH2-R13 Historical baselines/telemetry | P2/LOW | R12 | `benchmarks/**`, `docs/PERFORMANCE.md` | S/M; optional | Measured wall time/run counts, honest comparisons, no fabricated tokens/cost. |
| MH2-R14 Convenience improvements | P2/LOW | R12 | future optional UI/docs folders | S/M; optional | Owner-approved usability tests only; may not delay blockers. |

**Owner decision gates** before implementation: (1) confirm A is the provisional base, not accepted; (2) approve narrow transfer of B schema/typed-model concepts; (3) specify expected remote push/provider/credential permission boundaries and supported OS sandbox policy; (4) identify required hosted CI checks and Git branch rules; (5) authorize only a disposable end-to-end pilot and separately approve any future real-provider trial. **Do not merge or alter repo settings in this audit.**

**Release gate:** reviewed immutable integration SHA; no CRITICAL/HIGH unmitigated defect; all mandatory original clauses dispositioned (verified or explicitly owner-accepted limitation if permissible); active claim/fencing, approvals and command security demonstrated; all expected platform checks present and successful on exact integrated SHA; no skipped required checks; exact Git tree and manifests unchanged after checks; proof of independent adversarial E2E; source/secret scan; coordinator verification; **explicit owner acceptance**. Historic A green jobs alone cannot satisfy the gate.

## 11. Final canonical foundation recommendation

**Select Candidate A's code architecture as the provisional canonical development foundation.** It has demonstrably more of the *necessary behaviors*, not merely more files: transactional claim fencing, dependency levels and review states, Git actual-diff validation, a local command runner that persists RUNNING before execution, recoverability, active scheduler, conservative CI planning, approvals and owner-facing controls. The historical A three-platform run provides meaningful evidence of test execution on a code-equivalent ancestor.

**Use component-level combination, not codebase merging.** Preserve A's runtime; selectively add B's normalized `projects`/`dependencies` storage concepts, typed dataclasses and AC crosswalk after reviewing every field against original spec. Do not import B state mutation, registry approval, recovery, handoff or CLI behavior as-is. Redesign common trust boundaries before adding new features. Candidate B's implementation branch should remain available for historical reference, not be erased or called a failed AI model.

**Acceptance:** none. Candidate A is only a *foundation proposal* pending security/verification remediation and independent validation on a new integration SHA. Any owner choice to adopt a narrower manual-only prototype must explicitly document that this would **not** satisfy the full original V2 requirements.

## 12. Confidence and unresolved uncertainties

- **High confidence:** exact branch/PR/checkpoint metadata; A/B file inventory; major B direct state/command/lease/handoff defects; A's absent post-check HEAD check and lack of required hosted CI gate; historical A CI run's SHA and three OS outcomes. Confirmed by source/API calls, not author claims.
- **Medium confidence:** A's Git-worktree concurrency and process-liveness risks; script-pin bypass and secret leak opportunities, where actual exposure depends on owner's local process privileges, manifest policy and agent environment. Source supports missing guard; no live environment was exploited.
- **Low confidence / unverified:** real Windows double-click experience, real Claude/Codex integrations, true full E2E at pinned candidate SHA, GitHub branch protection current rule enforcement (connected app may lack administration permission), third-party installs, unknown native OS restrictions, actual cost/token savings.
- **Unresolved:** whether additional private handoffs or unpublished workflows exist outside source PRs; exact production permission model; acceptable limited mode; owner decisions on security boundary and CI required checks. No assumptions of absence beyond inspected GitHub results.

## 13. Structured coordinator handoff

```json
{
  "schema_version": 1,
  "task_id": "MH2-INDEPENDENT-AUDIT-2026-12-18",
  "title": "Independent comparative audit of Master Harness V2",
  "status": "audit_report_complete_no_acceptance",
  "date": "2026-12-18",
  "repositories": ["jenozu/master-harness", "jenozu/master-harness-v2"],
  "reference_sha": "9d52e9cfe8e63e5de023cb5836416d11ef638414",
  "candidate_a": {"branch": "build/v2", "pr": 1, "sha": "dc43d5e3ab86180b0f76a286b488c582b448ff4d", "weighted_score": 69.75},
  "candidate_b": {"branch": "build/manus-v2", "pr": 2, "sha": "abc5708e210d46f4e2c0fc438250599a5f137a9d", "weighted_score": 27.25},
  "restored_main_sha": "1bfad70c6e06d21831828eb16520086f1c8f01d1",
  "current_heads_verified_unchanged": true,
  "source_modified": false,
  "provider_activated": false,
  "ci_triggered": false,
  "owner_acceptance": false,
  "recommendation": "Candidate A provisional foundation; reviewed partial adoption of B relational schema/typed models/traceability; no branch merge until remediation",
  "blocking_findings": ["SEC-01", "SEC-02", "SEC-03", "SEC-04", "SEC-05", "SEC-06", "SEC-07", "COR-01", "COR-02", "COR-03", "COR-04", "COR-05", "COR-06", "COR-07", "COR-09", "COR-10"],
  "historical_ci": {"run_id": 50208513420, "head_sha": "0fcdee0e03c9907b11122676a4a1526433a28f6b", "platforms": ["ubuntu-latest", "windows-latest", "macos-latest"], "tests_each": 55, "pinned_final_ci_verified": false},
  "executed_in_this_audit": "5 small source-derived synthetic control-flow reproductions; no full candidate test suite or provider calls",
  "next_action": "Coordinator records this audit outside target repositories, requests owner direction, and authorizes isolated security-first integration assignments only after scope freeze",
  "mandatory_next_gates": ["R00 requirements map", "R01-R09 critical remediation", "R12 independent exact-SHA acceptance verification", "owner release decision"],
  "limitations": ["No Git clone access in audit container", "No pinned-current CI", "No real providers or paid API activity", "No branch protection admin read verified"]
}
```

**Handoff for coordinator (copy-ready):**  
Task: MH2-INDEPENDENT-AUDIT-2026-12-18 — Independent comparative audit  
Status: Report complete; both implementations **not accepted**  
Checkpoint: Original `9d52e9c`; A PR #1 `dc43d5e`; B PR #2 `abc5708e`; restored main `1bfad70` — heads unchanged  
Completed: Original reference/source assessment, scored comparison, 25-criterion crosswalk, 18 findings, integration map and remediation assignments  
Verification: authenticated GitHub source + historical A CI (run `50208513420` on ancestor `0fcdee0`); five **source-derived synthetic** local reproductions; original full repos **not** executed  
Outstanding: A final Git/evidence/hosted CI gate, process/owner permission separation, B critical omissions; required exact SHA + OS + adversarial E2E and owner security decisions  
Next: Preserve pins, approve A as **provisional** base only, open isolated reviewed remediation workstreams; **no merge, no release acceptance**.