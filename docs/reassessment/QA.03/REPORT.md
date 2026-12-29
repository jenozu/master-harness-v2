# QA.03 — Orchestration & Specification Compliance

**Verdict: REVISE. Functional completeness is not established. Owner acceptance is not granted.**

Master Harness V2 has a working deterministic coordinator, rather than merely scaffolding: task claims, dependency evaluation, worktrees, handoffs, command execution, verification, and downstream dispatch are implemented. Existing tests demonstrate short synthetic workflows. However, four high-severity functional defects prevent an unrestricted functional release recommendation, and a fifth defect violates mandatory graph validation. The current implementation cannot yet be relied on to coordinate an ordinary long-running software project without repeated intervention.

Assessed on December 29, 2026. This report completes QA.03 only.

## 1. Scope and checkpoint

| Item | Verified scope |
|---|---|
| Repository | `jenozu/master-harness-v2` |
| Branch and exact assessed SHA | `build/v2` at `f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc` |
| Current branch | GitHub `git/ref/heads/build/v2` returned that exact SHA during this review |
| Original audited checkpoint | `dc43d5e3ab86180b0f76a286b488c582b448ff4d` |
| Change boundary | GitHub comparison reports 10 commits ahead, zero behind; original checkpoint is the merge base |
| Authoritative specification | `master-harness-v2.md` at the assessed SHA |
| Original comparative audit | `audit/independent-comparison:docs/audits/INDEPENDENT_COMPARATIVE_AUDIT.md` |
| Original reference | `jenozu/master-harness` at `9d52e9cfe8e63e5de023cb5836416d11ef638414`; README retrieved, previous reference audit reused |
| PR | #1 observed open; no PR mutation performed |
| Local execution | Linux, Python 3.12.16; disposable synthetic Git repositories |

QA.01 owns authorization/security isolation. QA.02 owns incremental verification and evidence reuse. Their findings are not closed or rescored here. No cryptographic analysis was performed. No remote source, branches, settings, approvals, PRs, hosted workflows, or provider credentials were changed. No paid APIs or real AI agents were activated.

A Git clone through the available proxy failed due to certificate/authentication access. The GitHub connector successfully retrieved pinned source instead. Seventy-five local source/document/test files were checked against Git blob SHA-1 identifiers from the pinned tree; all matched after removing an extra newline introduced by local materialization. The final five-fixture run used these byte-exact files. This is a pinned source snapshot, not a complete Git checkout; all Git execution occurred in disposable fixtures. The raw outputs contain temporary paths that no longer need to exist for reproduction.

## 2. Evidence distinctions and reuse

| Evidence class | What was reviewed or performed | Meaning and limits |
|---|---|---|
| Independently executed | Five new focused fixtures in `qa03_repro.py`; final output `qa03-results.txt` | Each fixture asserts that a defect reproduces. `OK` means the defect was confirmed, not that the product passed acceptance. |
| Independently inspected source | Scheduler, graph, claim/lock lifecycle, recovery, worktrees, DB migration/restore, handoff validation, adapters, context packets, CLI, dashboard/reporting, discovery/converter, contracts; relevant existing tests | Supports implementation presence and control-flow conclusions; not a claim of exhaustive execution. |
| Verified existing hosted evidence | Run `52558490236`, six successful jobs; Ubuntu 3.12 job log inspected | Log reports 139 tests in 37.004 seconds, OK with two network-namespace skips. No new hosted run requested. |
| Reused prior evidence | Original audit; remediation findings/checklist/compliance matrices; independent round-1 and round-2 reports; existing regression definitions; selected final reproduction outputs | Reuse applies to the tested scenarios. It does not establish untested long-duration, cancellation, migration-edge, or resource-lock behavior. |
| Implementer rerun evidence | `verification/final-rerun/*` | These are explicitly implementer reruns, not a third independent review. Selected migration and handoff outputs inspected. |
| Unverified claims | Real Claude Code/Codex operation, real bidirectional switching, current double-click Windows experience, complete backup relocation to another machine | Prepared acceptance scenarios below; not treated as passing. |
| Environmental limits | No Windows/macOS desktop or authenticated provider execution in this workstream | Existing hosted OS results reused; no claim of local desktop/provider validation. |

Read: remediation README, reassessment instructions, SPEC_COMPLIANCE, FINDINGS_MATRIX, REMEDIATION_CHECKLIST, checklist.json, DECISION_REGISTER, EVIDENCE_LEDGER, INDEPENDENT_VERIFICATION, handoff.json, STATE, ROADMAP, ACCEPTANCE_TESTS, LIMITATIONS, and relevant operational docs. The repository reassessment instructions propose a full-suite rerun; the owner's targeted-only instructions take precedence. No complete suite or demo rerun was performed here.

Hosted provenance needs careful wording: the run metadata names head SHA `f7aaebc…`, but the inspected job log checks out `d36d430…`, the synthetic PR merge of `f7aaebc…` into `1bfad70…`. This is successful PR-integration evidence, not proof that the job executed a detached checkout of the head commit. QA.02 should reconcile any stronger exact-head claims. The current API's PR base metadata also differs from the base recorded in that historical job log; neither is evidence that this workstream modified main.

The final-rerun integration output `r1-r10_integration_worktree_adopted.out` shows the desired BLOCKED state followed by a TypeError in the reproduction's reporting code. It supports that refusal observation, not a clean passing test. Permanent regression definitions and hosted suite results provide separate evidence. This distinction is preserved rather than silently counting the output as green.

## 3. Relevant original findings: current disposition

| Original finding | Current QA.03 disposition | Basis |
|---|---|---|
| COR-02 live-worker lease expiry (originally Candidate B) | Candidate A's conservative non-reassignment behavior retained | `active/stale` claim uniqueness, identity-based recovery; Leases tests and hosted suite reused. No claim that this was originally an A defect. |
| COR-03 incomplete handoff schema in A | Substantially corrected for functional contract | Required typed fields, claim/session/generation, phase/worktree/base/head checks; malformed/stale handoff regression definitions and selected rerun output inspected. Security/evidence integrity conclusions remain with QA.01/02. |
| COR-04 typed dependencies/cycles (originally B) | A typed task edges implemented; mandatory graph completeness remains deficient | `implemented/verified/accepted` thresholds are real. QA03-F05 demonstrates an unvalidated phase cycle through an empty phase. |
| COR-05 cross-task ownership (originally B) | A task-level ownership implemented; command-level resource ownership incomplete | Transactional task/resource locks and scope serialization exist. QA03-F02 reproduces missing locks during concurrent AGENT verification. |
| COR-06 PID/worktree coordination in A | Material remediation implemented; overall scheduler lifecycle still incomplete | PID start identities, OS file lock, reserved-head checks and quarantine exist. QA03-F01/F03 are distinct lifecycle defects. |
| COR-08 migrations/backup | Substantially corrected, evidence reused | Versioned schema, backup before migration, rollback, integrity/FK checks, restore identity; existing migration regression and selected failure/rollback output inspected. V1 task conversion is a separate unresolved issue, QA03-F04. |
| COR-09 multi-repo contracts | Declared contract model implemented | Exact/major version checks, missing integration repository detection, snapshot of repository checkpoints and cross-repo tests. Version matching is not a substitute for a project's substantive integration tests. |
| COR-11 orphan checks | POSIX handling implemented; Windows residual remains | Recorded child identity, reconciliation and interrupted-run regression; Windows grandchildren are documented best effort. Real Windows crash behavior remains an acceptance scenario. |
| Original §§18–19 continuation/adapters gaps | Continuation implemented; real-provider behavior unverified | `continue` requires checkpoint/recovery text and has bounds; manual/mock/process adapters functional in source and prior tests. Claude/Codex presets are configuration starting points, not verified provider integrations. |
| Original §29 evidence visibility | Display substantially improved | Dashboard renders verifications, release results, quarantine, handoffs, active work and decisions; source inspected. Desktop interaction not executed. |
| Original §§30–37 onboarding/migration/pilot gaps | Partial closure | Docs, examples and converter exist; converter dependency loss confirmed; real provider/desktop gates remain open. |
| COR-01/07/10 and SEC findings | No closure decision by QA.03 | Exact evidence reuse, check selection and security authorization belong to QA.02/01. |

No conclusion here reopens corrected defects solely because old reports found them before remediation. Conversely, green historical tests cannot close a newly reproduced path they did not cover.

## 4. Mandatory functional requirement reconciliation

Status: **Implemented** means source plus applicable reused execution evidence; **Partial** means a material gap or limited demonstration; **Unverified** means implementation/configuration exists without relevant live acceptance evidence. Requirements outside QA.03 are explicitly assigned, not silently marked satisfied.

| Specification / required capability | QA.03 reconciliation |
|---|---|
| §§1–2 mission, deterministic autonomous coordination | Partial. Real local engine exists and short workflows progress automatically; F01/F02/F03 prevent a general autonomy claim. |
| §3 reference audit | Existing pinned reference audit reused and original README retrieved; no repeat comprehensive reference audit. |
| §4 layers A–F | Implemented: configuration, planning/discovery, coordinator, executor, adapters, reporting/UI. `core.py` remains large; architectural cleanup is not required in this targeted assignment. |
| §5 local portability/no paid services | Python stdlib, SQLite and Git implementation; hosted multi-OS evidence reused. Real desktop and provider execution unverified. |
| §6 onboarding and capability inventory | Implemented inventory/proposed-command flow, language/package/lockfile/test/docs/CI/branch/worktree/instruction/migration/environment discovery. Discovery is heuristic and requires manifest review. No blind execution. |
| §7 planning, fields, typed DAG | Structured fields, dependencies, output/acceptance/scope/capability/retry metadata stored. Markdown import creates conservative HUMAN drafts; planning packet delegates semantic plan authoring. F04/F05 remain. Estimates are stored, not scheduled; the specification asks for estimates, not an optimizing resource estimator, so this alone is not a new mandatory defect. |
| §8 SCRIPT/AGENT/REVIEW/HYBRID/HUMAN | Implemented routing. SCRIPT runs without a model; review is independently assigned; HUMAN opens a queue. HYBRID uses agent implementation plus deterministic verification. |
| §§9–10 local command execution | Timeouts, expected exits, logs, result classifications, bounded command infrastructure retries and executor exist. F02 resource locks and F03 cancellation incomplete. Authorization/isolation details deferred to QA.01; result reuse deferred to QA.02. |
| §11 claims/leases/fencing/liveness | Transactional claim creation, single active/stale assignment, generation/session, heartbeat/expiry/PID start identity and recovery are implemented. Unknown manual-worker liveness conservatively requires confirmation. Long-running observation is deficient under F01. |
| §12 exclusive files/resources/worktrees | File scopes, named task resources, reserved branches/worktrees and scope checks implemented. Task isolation is cooperative within OS boundaries (QA.01). Command resource exclusion fails under F02. |
| §13 integration coordination | Candidate stacking, isolated task/integration trees, baselines, conflict blocking, exact repository checkpoint maps and optional independent review exist. Automatic conflict resolution and remote publication are deliberately absent; neither is required to prove local coordination. |
| §14 persistent state, migration, backup/import | SQLite WAL/FULL, transactions, normalized snapshots, event history, migrations, backups and recovery import implemented. Imports are non-authoritative and do not restore completion as fact. Cold relocation of state plus Git/worktrees remains unverified. |
| §15 task states/completion | Explicit legal transitions and separation of implementation/verification/approval exist; task and phase completion derive from state. Authorization review remains QA.01. F04/F05 undermine dependency validity around those states. |
| §16 structured handoffs | Required functional fields and rejection paths implemented; recommendations do not directly dispatch unauthorized tasks. Tests supplied by agents are descriptive; executor results drive verification. |
| §17 autonomous progression/failure isolation | Actual collect→reconcile→execute→promote→dispatch loop, retries and independent workstreams demonstrated by existing tests. F01 stops ordinary active sessions; F02 causes avoidable failures; F03 leaves cancellation incomplete. Arbitrary-exception fuzzing was not performed and is not claimed. |
| §18 fresh sessions/context/continuation | Focused packets, budget-limited optional context, dependency summaries, exact workspace/output contract, explicit continuation checkpoints and max continuation count implemented. Required packet sections can exceed the nominal optional-context budget; no strict total-size guarantee claimed. Real fresh provider sessions unverified. |
| §19 manual/mock/process/Claude/Codex | Manual packet/inbox, deterministic mock, generic process lifecycle/error classification implemented. Claude/Codex are presets over the process adapter. Fake-CLI success does not validate installed CLIs, authentication, write permissions or model output behavior. |
| §20 usage limits/routing | Deterministic work avoids models; concurrency/assignment/attempt bounds, capability/complexity routing, usage regex/cooldown and preserved-work retry implemented in mock/fake evidence. Live usage-limit detection and switching unverified. No automatic same-provider cooldown wake-up demonstrated. |
| §§21–23 verification/CI/evidence | Mechanisms and UI integration present. Check selection, exactness, evidence reuse and hosted gate acceptance conclusions reserved for QA.02. Successful existing PR run inspected without rerunning it. |
| §24 human decisions | Queue, approval state and affected-stream pause implemented; source and prior E2E tests reused. Operational authorization/security decision reserved for QA.01. |
| §25 security | QA.01; no independent security acceptance granted here. |
| §26 multi-repo integration | Cross-repo dependencies, per-repo worktrees/baselines, declared versions, integration checks and checkpoint maps implemented. Repository-specific authorization assessment reserved for QA.01. |
| §27 restart/crash/shutdown/recovery | Durable claims/runs, dead-worker reconciliation, preserved dirty work, duplicate prevention and restart tests implemented. F01/F03 affect observation/shutdown; Windows descendant termination and relocation remain unverified. |
| §28 CLI | Init/discover/plan/validate/status/next/start/pause/resume/reconcile/recover/tasks/checks/handoffs/approvals/agents/CI/dashboard/export/doctor plus migration/backup/restore are real handlers. Machine-readable output and dry-run exist on relevant commands. `pause --cancel-running` fails its intent (F03); start/resume inherit F01. |
| §29 dashboard | Required project/phases/tasks/dependencies/agents/checkpoints/commands/decisions/handoffs/evidence/CI-plan/pause visibility is rendered; loopback server exists. This is a read-only status UI; CLI is the control interface. Browser/Windows usability unverified. |
| §30 docs/templates/migration | Required operational documents and examples present in pinned tree; important workflows inspected. Migration cannot be treated as complete until F04 is corrected. |
| §31 implementation gates | Phase 8, real-agent trial and owner acceptance remain open in ROADMAP. A checked remediation task does not override these gates. |
| §32 mandatory demonstrations | Existing tests cover ordinary claims/scopes/dependencies/crash/retry/handoff/E2E flow. New fixtures expose missing long-running/cancel/command-resource/phase/migration cases. Existing acceptance matrix itself labels time overlap Partial. No claim that every acceptance requirement passes. |
| §33 measurements | Local assignments/commands/reuse/failures/recovery/decisions/wait/elapsed counters implemented. Concurrent throughput and complete before/after measurements remain partial; no fabricated token/cost savings required or supplied. Non-blocking measurement completion, not a reason to rerun the suite. |
| §34 development workflow | Durable checklist, checkpoints and independent prior verification exist. Self-hosted deterministic suite execution documented; complete remediation orchestration was not demonstrated. Historical process cannot be retroactively established by new tests. |
| §35 boundaries | This review remained read-only remotely and used synthetic fixtures. Earlier repository-setting/history claims were not comprehensively re-audited. |
| §§36–37 completion/delivery | Working application/docs/demo artifacts exist; functional release recommendation withheld for F01–F05 and unverified provider/desktop acceptance. Owner retains final acceptance. |
| §38 historical start directive | Not an additional QA.03 implementation task. |

The specification allows provider/OS capabilities to be marked unverified when unavailable. Those limits are not invented implementation failures. They nevertheless prevent claiming demonstrated real-provider completeness.

## 5. New findings and targeted corrections

### QA03-F01 — Active scheduler stops after 500 cycles

**High; release-blocking.** Affects §§17,18,19,27,28,32. Source: [scheduler.py lines 23–55](https://github.com/jenozu/master-harness-v2/blob/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc/harness/scheduler.py#L23-L55), `cmd_start`/`cmd_resume` in cli.py.

`run(max_cycles=500)` counts ordinary idle process observations as cycles. It returns after that count even when an automated agent is still running. The CLI calls this default and exposes no cycle-budget setting or explicit budget-exhausted explanation. At 0.5 seconds per idle observation, it permits roughly 250 seconds of idle waiting plus cycle overhead, while adapter timeout defaults to 3600 seconds. It clears `scheduler_pid`, returns BLOCKED, and leaves the live worker claim/session outstanding. Without a coordinator, a later handoff cannot advance downstream work until another invocation.

Executed `test_scheduler_default_budget_exits_with_running_agent`: the actual default 500 iterations ran with sleep patched to avoid waiting. Result: 499 wait calls; task A RUNNING; adapter still running; outcome blocked; scheduler owner null. This establishes the counter/control flow, not a measured 250-second wall-clock provider trial.

Correction: separate no-progress retry/cycle protection from waiting on known live processes. Continue observation until completion, pause, explicit wall-time/budget policy, timeout, or infrastructure failure. If an intentional budget is reached, report it explicitly and leave a recoverable watcher/continuation contract. Test a process lasting beyond the old boundary and verify automatic handoff collection and downstream dispatch without a second start.

### QA03-F02 — Manifest command resources are not locked during AGENT verification

**High; release-blocking.** Affects §§10–12,17,32. Source: [core.py lines 188–198](https://github.com/jenozu/master-harness-v2/blob/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc/harness/core.py#L188-L198), core.run_checks/verify; scheduler.cycle; executor.run.

`_wanted_locks` imports command `resources` only for SCRIPT task claims. AGENT verification occurs after its implementation claim ends, with no command-resource acquisition in `verify`, `run_checks`, or executor.run. Parallel verification jobs can therefore use the same named test database or local port simultaneously despite a manifest declaration.

Executed two independent implemented AGENT tasks, both checking a command with `resources:["test-database"]` and `resource_class:"database"`. The disposable script uses an exclusive filesystem marker to model exclusive database ownership. One run acquired it; the other printed RESOURCE_COLLISION and exited 9. The scheduler completed one task and blocked the other on an avoidable failed check.

Correction: acquire/release transactional resource reservations at command execution/verification lifetime for every task type and direct check entry point. Contention must defer execution, not consume a task failure attempt. Account for widened/tier-added checks. Verify same-resource serialization and distinct-resource overlap with targeted fixtures. Adding duplicate task resources manually is a configuration workaround, not fulfillment of command-level ownership.

### QA03-F03 — Pause with cancellation leaves automated worker alive

**High; release-blocking.** Affects §§10,19,27,28. Source: scheduler.run lines 39–41; scheduler.collect cancellation branch; [cli.py lines 218–230](https://github.com/jenozu/master-harness-v2/blob/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc/harness/cli.py#L218-L230).

`pause --cancel-running` sets both paused and cancel_requested. The run loop checks paused and exits before collect can call adapter.cancel. A process can continue writing after the owner requested cancellation and received a paused result.

Executed an actual ProcessAdapter child sleeping for 20 seconds. At a cycle boundary, set exactly the same two metadata flags as the CLI. Scheduler returned paused/exit 5 while adapter status remained running. The fixture then explicitly killed and waited for its own disposable child.

Correction: handle cancel_requested before the paused early exit, stop and reap supported workers, record outcomes, and preserve claims conservatively if termination cannot be proved. Plain pause may intentionally leave work running, but cancellation must differ. Test child and supported descendant termination and subsequent resume. Windows descendant behavior must remain explicit until demonstrated.

### QA03-F04 — V1 converter silently removes prerequisites

**High; release-blocking for migration and mandatory specification deficiency.** Affects §§3,7,14,27,30. Source: [discover.py lines 234–244](https://github.com/jenozu/master-harness-v2/blob/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc/harness/discover.py#L234-L244), docs/MIGRATION_FROM_MASTER_HARNESS.md; tests/test_migration_v1.py.

The converter drops completed V1 tasks from the executable plan and removes every dependency on them. It also removes references to missing tasks. Documentation says completed tasks are done-but-unverified and are not treated as satisfied prerequisites, but removing their edges has the same scheduling effect as satisfying them. Missing references never reach the graph validator.

Executed input: T1 status done; open SCRIPT T2 depends on T1 and nonexistent T99. Output: only T2, depends_on empty, review_needed empty, T1 listed done-unverified in the report. After ordinary synthetic trust of that draft, T2 reached COMPLETED without prerequisite re-verification or missing-reference resolution. The current migration test explicitly expects the dependency deletion, so its green result cannot establish the stronger documented safety property. The converter writes an untrusted draft and requires owner review, which limits exposure; it does not justify silently losing constraints.

Correction: retain unresolved prerequisite edges with re-verification placeholder tasks or explicit blocking migration decisions. Report every missing reference and do not erase it to make validation pass. Preserve cancellation separately from completion and make any intentional pruning visible and owner-selected. Test done, cancelled, missing, parent/subtask and mixed prerequisite cases; no dependent dispatch until each retained requirement is resolved.

### QA03-F05 — Phase graph cycles are missed through empty phases

**Medium; mandatory specification deficiency.** Affects §§7,15,17,32. Source: [graph.py lines 10–40](https://github.com/jenozu/master-harness-v2/blob/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc/harness/graph.py#L10-L40).

Validation checks phase reference existence, but runs cycle detection only over tasks after expanding immediate phase dependencies. A cyclic phase graph with an empty phase can lose the cycle during expansion.

Executed phases 1→2 and 2→1, with task A only in phase 1. Project construction succeeded; validate_graph returned []; A became READY. This is not the task-cycle case already covered by existing tests.

Correction: validate phase and task DAGs independently; reject phase self-cycles and cycles containing empty phases before task expansion. Define empty-phase readiness and transitive ordering explicitly. Reject duplicate phase identifiers rather than silently replacing definitions if that behavior is addressed in the same focused validation change.

No unrelated optional enhancement is required to close this report. Arbitrary exception handling, strict context budgets and richer telemetry are not promoted into confirmed release blockers without targeted evidence.

## 6. Verification executed

Final command: `python qa03_repro.py > qa03-results.txt 2>&1`.

Five fixtures completed in 2.121 seconds on Python 3.12.16, with zero fixture errors. All five assert undesirable behavior and therefore confirm the listed defects. An initial exploratory run produced the same results; it was repeated once after restoring byte-exact snapshot content. No full-suite execution, hosted trigger, real provider invocation, benchmark rerun, or comprehensive audit was performed.

Reproduce against a disposable pinned checkout by setting `HARNESS_QA03_SOURCE` to its absolute path, then running the script. It imports the candidate's existing tests/support.py, uses throwaway test identities solely for functional project setup, creates synthetic repositories, and cleans up its disposable child. The resource fixture relies on overlapping short checks; under an unusually serialized host it may need a larger fixture sleep to expose concurrency. No product source modification is part of reproduction.

## 7. Applicable original weighted rubric

These are independent QA.03 judgments using the original categories and weights, not arithmetic credit for checklist completion. Security (20%) and Verification/test quality (10%) are deferred. No overall project total or final acceptance score is issued.

| Category | Weight | Original A /10 | QA.03 /10 | Weighted points | Rationale |
|---|---:|---:|---:|---:|---|
| Architecture & maintainability | 15% | 8.0 | 8.0 | 12.00 | Real layered implementation; coordinator remains large. |
| Persistence & recovery | 15% | 7.5 | 8.0 | 12.00 | Migration/identity/recovery remediation; cancellation and live observation remain deficient. |
| Autonomous orchestration | 15% | 7.5 | 6.0 | 9.00 | Short workflows work; default active-session cutoff is a central practical limitation. |
| Concurrency & conflict prevention | 10% | 7.0 | 6.5 | 6.50 | Strong task claims/worktrees; missing command-resource exclusion is reproduced. |
| Specification compliance | 10% | 7.0 | 6.5 | 6.50 | Broad implementation; five mandatory defects and unverified real-provider acceptance. |
| Usability & portability | 5% | 7.5 | 7.5 | 3.75 | Rich CLI/status/docs; migration and desktop gaps limit uplift. |
| **Applicable subtotal** | **70%** | **52.25/70** | — | **49.75/70** | Not an overall score; remaining 30 points belong to other workstreams. |

The lower subtotal reflects newly confirmed functional paths that the previous evidence did not cover. It does not imply rollback of the substantial remediation that was inspected.

## 8. Minimum desktop and real-provider acceptance plan

Prepare these only after targeted corrections and QA.01/02 clearance where relevant. Do not run them against production or unrelated active projects. No authorization for real-provider activation is inferred from this report.

| Scenario | Minimum procedure | Required observable result |
|---|---|---|
| D1 Windows onboarding and owner interface | Disposable new repo plus disposable adopted repo. Run double-click launcher/PowerShell from a directory with spaces; init, discover, validate, reviewed trust, start. Open loopback dashboard in owner's Chrome. | Correct executable/project resolution; useful doctor/errors; inventory not executed blindly; CLI/dashboard agree on implemented vs verified vs accepted state and pending decisions. |
| D2 Windows interruption/cancellation/recovery | Long fake CLI with a child, partial uncommitted file and independent SCRIPT work. Pause/cancel, terminate scheduler, restart; then backup/restore once in a disposable copy. | Cancellation reports proven termination or explicit residual; no competing reassignment while alive; files/checkpoints preserved; independent work continues; completed assignments not duplicated. A real Windows restart can be combined with this single scenario. |
| P1 Real provider task and downstream progression | Owner selects installed Claude Code and Codex versions and authorized sign-in. Give each one a tiny scoped implementation/review task over the documented process adapter; one task must remain active beyond the former cycle boundary. | Actual launch/authentication/write access works; valid outbox contract, preserved logs, exact commits; deterministic checks and downstream task dispatch automatically; no ordinary “continue” prompt. |
| P2 Bidirectional persisted continuation | Claude creates a committed partial checkpoint plus continuation instructions; stop cleanly, close harness, reopen from SQLite/worktree only and finish with Codex. Repeat a small reverse direction. Use injected fake usage-limit failure to test limit classification; do not deliberately exhaust paid quotas. | Both directions preserve task identity, generation, commits and dirty work; no earlier conversation required; no double assignment; unavailable provider cooldown routes to an available adapter or clearly reports infrastructure unavailability. |
| I1 Resources/graphs/migration | Use the new focused automated regressions for F02/F04/F05 rather than a separate manual pilot. | Resource contention defers, original edges survive conversion, cyclic phases refused. No repeated manual acceptance needed for deterministic facts. |

Capture CLI versions, OS/Python/Git versions, reviewed adapter configuration, event/claim/handoff IDs, exact checkpoints, command outcomes and sanitized logs. Authentication or paid usage decisions stay with the owner; no token/cost estimate is invented.

## 9. Remaining blockers and owner decisions

Release-blocking: F01 default scheduler lifetime; F02 command-resource locking; F03 cancellation; F04 migration constraint loss. F05 must also be corrected for mandatory DAG compliance. No owner decision is needed to authorize or choose these straightforward fixes in a subsequent implementation assignment; this assignment explicitly forbids implementing them.

Owner decisions remain O-01 OS boundary, O-02 branch protection, O-03 per-project required hosted checks, O-04 real-provider trial, O-05 acceptance. QA.03 specifically needs the owner to choose the desktop/provider trial environment and authorize live authenticated provider execution when ready. O-01/O-02 security conclusions belong to QA.01; O-03 and exact CI/evidence conclusions belong to QA.02. They must not be mistaken for permission to merge or for final acceptance.

The unidentified historical intermittent test failure in EVIDENCE_LEDGER remains an existing uncertainty. It was not investigated here because no failing test identity or newly implicated QA.03 path justified an additional broad run.

## 10. Coordinator handoff and final verdict

**REVISE.** Substantial implementation is present, but functional completeness fails on the reproduced lifecycle, resource, migration and graph paths. Real-provider behavior remains explicitly unverified. This is an actionable revision verdict, not BLOCKED due to lack of source access, and not owner acceptance.

Next assignment: correct F01–F05 on a separately authorized implementation branch; keep changes confined to scheduler/cancellation, command-resource reservation, migration and phase validation. Add focused regressions with the acceptance outcomes above. Reassess only changed paths and their material dependencies. Do not start a new comprehensive audit or rerun hosted CI solely because this report exists. Coordinate any later broader/hosted run through the owner/coordinator's authorization.

QA.01 receives no newly asserted security defect from this report. QA.02 receives the PR-merge-checkout provenance observation and the final-rerun script-error evidence caveat for its existing evidence review. Neither workstream is assigned extra research here.

Machine-readable handoff: `QA.03-HANDOFF.json`. Reproduction/output files accompany this report in the evidence archive. Workstream stopped after reporting; no corrections implemented and no final acceptance granted.
