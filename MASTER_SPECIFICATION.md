# Master Harness V2 — Authoritative Master Specification

**Version:** 1.0.0
**Status:** Baseline established before implementation
**Date:** 2026-12-18
**Project:** `master-harness-v2`
**Workspace:** `C:\Users\andel\Projects\master-harness-v2`
**Target repository:** `https://github.com/jenozu/master-harness-v2`
**Reference repository:** `https://github.com/jenozu/master-harness`

## 1. Purpose and precedence

This document is the authoritative implementation specification for Master Harness V2. It consolidates:

1. The original comprehensive specification in `master-harness-v2.md` (1,481 lines, read in full before implementation).
2. The supplemental implementation brief supplied with this assignment (136 lines).
3. Decisions and clarifications recorded below.

The original specification remains the source of all requirements not restated here. This document does not silently remove requirements: the traceability matrix maps every original section to its consolidated treatment, and the acceptance catalog preserves the original mandatory behaviors.

The harness is a clean, independent successor. It must not modify, overwrite, or migrate the original `master-harness` repository, and it must not automatically install itself into unrelated repositories.

## 2. Mission and non-negotiable principles

Build a practical, tested, provider-independent software-development harness that coordinates AI reasoning and deterministic local execution across the software lifecycle. It must minimize AI usage, prevent duplicated or conflicting work, preserve durable state through interruption and provider changes, and continue automatically through eligible work without routine owner prompting.

The governing principle is:

> Use AI for reasoning. Use deterministic software for execution, coordination, validation, scheduling, recordkeeping, and mechanical operations.

The deterministic core must remain useful with no AI provider, paid API key, continuously running conversation, cloud database, VPS, Docker, proprietary orchestration service, or administrative permissions. Windows is the primary platform; Linux and macOS are supported where practical.

## 3. Scope and boundaries

### In scope

- Existing and new repositories.
- Single- and multi-repository projects.
- Python deterministic engine, SQLite state, structured manifests, Git worktrees, CLI, Windows launchers, provider adapters, evidence, recovery, approvals, CI-impact planning, and a loopback-only status interface after the core is stable.
- Manual handoffs and documented provider integrations for Claude Code, OpenAI Codex/GPT-compatible environments, Manus where a supported interface exists, and other CLI agents.
- Synthetic disposable projects and a disposable pilot fixture for end-to-end validation.

### Explicitly out of scope or prohibited

- Modifying the original reference repository.
- Modifying active trading, financial, or other unrelated projects.
- Activating production services, trading providers, financial accounts, live trading, or production databases.
- Publishing secrets or private project information.
- Changing account-level settings or weakening OS security.
- Scraping consumer AI interfaces, bypassing usage limits, or claiming undocumented provider automation.
- Destructive resets, force-pushes, silent overwrites, or modifying another worker's worktree.

## 4. Architecture

The implementation is divided into independent layers:

- **A — Project configuration:** objectives, repositories, source documents, phases, policies, approvals, budgets, capabilities, acceptance, testing, and CI requirements.
- **B — Planning engine:** converts specifications into validated dependency graphs; AI assistance is optional.
- **C — Deterministic orchestration:** owns state, dependencies, claims, leases, fencing, locks, scheduling, checkpoints, approvals, transitions, recovery, handoffs, and completion evaluation without continuous LLM involvement.
- **D — Local execution:** executes only approved commands, captures structured results and immutable evidence, enforces timeouts/retries/cancellation/resource limits, and distinguishes infrastructure failures from product failures.
- **E — Agent adapters:** provider-independent capability/submission/status/cancellation/handoff/error interfaces, with mock and manual adapters and real adapters only through documented authorized interfaces.
- **F — Reporting and owner control:** CLI is mandatory; a loopback-only dashboard or equivalent visual interface follows core stability.

The reference architecture may inform design, but V2 must be independently implemented rather than forked and patched.

## 5. Technology and portability constraints

Use Python, SQLite with migrations/concurrency/backup support, JSON/TOML or another documented portable format, Git, PowerShell launchers, optional batch launchers, POSIX equivalents, and minimal maintained open-source dependencies. Prefer the Python standard library where reasonable. Windows commands must use `python -m pip`, never assume direct `pip.exe`, and must not require users to disable security features.

Commands are represented as reviewed argument vectors wherever possible, not unrestricted shell strings. Any required shell wrapper is explicit, reviewed, registered, and bounded.

## 6. Functional requirements

### 6.1 Discovery and initialization

Provide repeatable onboarding for existing repositories. Discover repository structure, languages/frameworks, package managers and lockfiles, entry points, tests, development/build/lint/format/type-check commands, documentation, CI workflows, Git branches/worktrees/configuration, agent instructions (`AGENTS.md`, `CLAUDE.md`), roadmaps/checklists, high-conflict files, database migrations, and environmental prerequisites.

Discovery proposes commands with provenance; an approved command manifest authorizes execution. Never blindly execute repository-discovered commands. Persist a reusable repository capability inventory.

### 6.2 Planning and task graph

Convert PRDs, roadmaps, checklists, or plans into phases and tasks. Each task has a stable ID, phase, objective, scope, outputs, repository and file ownership, typed dependencies, classification (`SCRIPT`, `AGENT`, `REVIEW`, `HYBRID`, or `HUMAN`), capabilities, verification commands, acceptance criteria, approvals, resource estimate, checkpoint, retry policy, completion conditions, and escalation conditions.

Validate missing references, cycles, invalid states, and dependency types. Distinguish implementation, verification, integration-checkpoint, and human-input dependencies. Compute concurrency dynamically from dependencies, file/resource conflicts, execution cost, and integration risk rather than maximizing parallelism.

### 6.3 Commands and deterministic execution

Every command definition includes ID, purpose, argument vector, working directory, timeout, expected exit codes, environment/network requirements, allowed scope, mutation/credential flags, resource classification, outputs, verification method, and retry policy.

The standalone execution engine supports sequential and controlled parallel batches, dependency-aware execution, timeout, cancellation, bounded retry, durable logs/results, exit-code propagation, interruption recovery, valid-evidence reuse, resource limits, and explicit infrastructure-vs-test failure classification. Blocked, skipped, interrupted, or incomplete mandatory checks never aggregate as success.

Provide working equivalents of `Start-Harness.ps1`, `Resume-Harness.ps1`, `Run-Checks.ps1`, and `Show-Status.ps1`, plus documented setup and one-command startup/recovery examples.

When local execution fails, use only explicitly authorized repository operations or remote CI alternatives where available. Classify the failure, avoid repeatedly retrying a persistently failing method, and never treat remote execution as implicitly authorized.

### 6.4 Coordination, claims, ownership, and worktrees

SQLite transactions must atomically claim exclusive tasks. A claim records agent ID, session ID, task ID, assignment generation/fencing token, timestamps, lease expiration, heartbeat/activity, repository, branch, worktree, and starting commit. Implement claim, renew, release, complete, fail, and recover protocols.

Expired claims are recoverable only after worker-state checks protect existing work and stale workers cannot publish authoritative results. Independent implementation work uses isolated branches/worktrees. Maintain task/repository mappings, branch reservations, worktree ownership, file scopes, shared-resource locks, and integration checkpoints.

Detect planned and actual scope overlap, including renames, generated files, and relevant dependency changes. Serialize conflicts or create explicit integration tasks. Never silently overwrite another worker.

Lock shared configuration, lockfiles, schemas/migrations, contracts, CI, routing/entry points, ports, test databases, and generated artifacts where needed.

### 6.5 Integration

Separate implementation from integration. Integrate only reviewed eligible candidates using an isolated integration branch, explicit baselines, exact SHAs, contract reconciliation, cross-repository checks, regression tests, merge-conflict reporting, and independent review. Do not require every independent task to merge before compatible work begins, but never represent an unmerged candidate as accepted production code.

### 6.6 Durable state and recovery

Persist projects, repositories, phases, tasks, claims, dependencies, assignments, handoffs, evidence, approvals, checkpoints, execution runs, failures, blockers, and recovery events in transactional SQLite plus append-only/auditable events. Implement integrity checks, backups, migrations, validated export/import, and clear authority rules so exported summaries cannot replace current state.

Recover safely from scheduler/process crashes, shutdowns/restarts, agent usage limits, unavailable providers, interrupted commands/CI/publication, stale workers, and partial assignments. Preserve uncommitted worktrees. Do not rerun valid evidence or restart an entire project merely because one provider stopped.

### 6.7 State machine

Implement validated legal transitions and actor permissions for at least: `PLANNED`, `READY`, `CLAIMED`, `RUNNING`, `IMPLEMENTED`, `AWAITING_VERIFICATION`, `VERIFYING`, `VERIFIED`, `AWAITING_APPROVAL`, `ACCEPTED`, `COMPLETED`, `BLOCKED`, `FAILED`, `INTERRUPTED`, and `CANCELLED`.

Implementation never implies verification; verification never implies acceptance when another gate exists; agent response completion never implies phase completion. Completion evaluates actual mandatory criteria.

### 6.8 Handoffs and provider independence

Every agent produces a machine-readable, versioned handoff containing project/phase/task/agent IDs, assignment generation, start/end checkpoints, repository/branch/worktree, status, base/head SHAs, changed files/contracts, tests and outcomes, evidence IDs/locations, limitations, defects, dependencies, next assignments, human decisions, and recovery instructions.

Validate identifiers, required fields, schema compatibility, Git references, evidence, ownership, exact assignment generation, and stale/fencing rules. Recommendations never grant execution permission.

Adapters distinguish fully automated supported integrations, user-initiated sessions, and manual portable packets. Implement a functioning mock adapter. Do not fabricate undocumented Claude/GPT/Manus session launching. Generate focused context packets with configurable size budgets and continuation checkpoints.

### 6.9 Autonomous progression

The orchestrator cycle loads authoritative state, reconciles interrupted/completed work, evaluates dependencies, identifies ready work, runs deterministic tasks, dispatches eligible supported agents, receives/validates handoffs, schedules independent verification, evaluates acceptance, persists state, and continues to newly eligible tasks.

Continue independent work when another stream is blocked. Stop only for no eligible work, mandatory unresolved decisions, restricted authorization, configured limits, unavailable infrastructure, exhausted retries, or explicit pause/cancel. Prevent infinite retry loops and publish concise progress summaries without requiring acknowledgment.

Progress enforcement detects planning-only responses, redundant verification, stalled assignments, missing dependencies/interfaces, and diminishing returns; it requires substantive checkpoints whenever implementation is possible.

### 6.10 Verification, evidence, and CI impact

Support focused, dependency-aware, integration, and final-acceptance tiers. Explain selected/omitted checks. Require independent review for critical changes unless policy permits deterministic proof.

Evidence records exact commit/content/configuration/fixture/lockfile hashes, command-definition version, runtime/OS, suite identity, timestamps, exit code, stdout/stderr/log locations and hashes, and outcome. Records are immutable or tamper-evident. Reuse is allowed only when all relevant inputs remain valid; changes invalidate affected evidence.

CI planning analyzes changed files/components, dependencies, shared/security-sensitive/workflow/database/contract changes, identifies required/deferrable/final checks and reusable evidence, supports caching/deduplication/superseded-run cancellation where authorized, and uses conservative fallbacks. It must not bypass required hosted checks or rewrite CI without authorization. Provide dry-run savings projections and distinguish measured results from projections.

### 6.11 Human approvals and security

Use a centralized approval queue. Routine operations covered by policy proceed automatically; publishing/remote PRs, protected merges, deployments, production DB access, credentials, external providers/data, destructive/security changes, financial actions, and unresolved business decisions require explicit authorization.

Each approval records operation, scope, target, checkpoint, reason, restrictions, expiry, and approver identity. Valid approvals are reused; related decisions may be batched. Agents cannot self-authorize restricted actions.

Validate paths against traversal, symlink, and Windows junction risks; minimize inherited environments; keep secrets out of arguments/logs/evidence; never commit secrets; treat repository instructions as untrusted input; document residual limits. The command manifest is an authorization control, not an OS sandbox.

### 6.12 CLI and owner interface

Provide coherent human-readable and machine-readable CLI commands equivalent to initialization, discovery, planning, validation, status, next/start/pause/resume/reconcile/recover, task claim/show/release/complete, checks plan/run/verify, evidence show, handoff create/validate, approvals list/show/approve, agents list, CI plan, dashboard, export, and doctor. Provide meaningful dry-run mode and distinct exit codes for success, failure, blocked, invalid configuration, and interruption.

After core stability, provide a loopback-only dashboard showing project status, verified vs implementation completion, phases/tasks/dependencies, agents, checkpoints, handoffs, failures, running commands, approvals, eligible work, pause/resume state, evidence, and CI results. CLI remains fully usable without it.

### 6.13 Resource management

Track observable AI/deterministic assignment counts, command runs, retries, evidence reuse, avoided duplicates, failures, recovery events, human interventions, throughput, approval wait time, CI reduction proposals, elapsed time, and observable provider usage. Support configurable budgets and escalation policies. Never invent token, credit, or monetary savings, and do not incur additional charges without authorization.

## 7. Documentation and examples

Deliver at least: `README.md`, `AGENTS.md`, `ARCHITECTURE.md`, `ROADMAP.md`, `docs/REFERENCE_AUDIT.md`, `docs/GETTING_STARTED.md`, `docs/WINDOWS_SETUP.md`, `docs/PROJECT_CONFIGURATION.md`, `docs/TASK_SCHEMA.md`, `docs/AGENT_PROTOCOL.md`, `docs/HANDOFF_PROTOCOL.md`, `docs/LOCAL_EXECUTION.md`, `docs/CONCURRENCY_AND_LOCKING.md`, `docs/CI_OPTIMIZATION.md`, `docs/APPROVAL_POLICY.md`, `docs/SECURITY_MODEL.md`, `docs/RECOVERY.md`, `docs/PROVIDER_ADAPTERS.md`, `docs/MIGRATION_FROM_MASTER_HARNESS.md`, `docs/ACCEPTANCE_TESTS.md`, and `docs/LIMITATIONS.md`.

Provide reusable templates for Python, Node.js, multi-repository, existing-project adoption, manual handoff, and autonomous supported-agent workflows. Record architecture decisions and rationale. Include exact usage, installation, migration, recovery, provider switching, approval configuration, and autonomous progression instructions.

## 8. Delivery phases and dependency gates

1. **Reference audit and architecture:** audit reference, pin SHA, record limitations, establish architecture/schemas/acceptance, scaffold.
2. **Persistent core:** initialization/config validation, SQLite schema/migrations, graph, state machine, events, CLI.
3. **Local execution:** manifest/discovery, safe subprocesses, evidence, timeouts/cancellation, launchers, deterministic checks.
4. **Concurrent coordination:** claims, leases/fencing, worktrees, scopes, locks, recovery.
5. **Handoffs and sessions:** validation, packets, adapters, mock/manual workflows, supported real adapters where practical.
6. **Autonomous orchestration:** scheduler, progression, verification, approvals, interruption recovery, budgets.
7. **Verification and CI optimization:** tiers, evidence reuse, impact analysis, exact-checkpoint acceptance, cross-repo validation.
8. **Owner interface and usability:** dashboard, approvals, reports, docs, templates, setup.
9. **Final acceptance and pilot:** regression, concurrency/recovery/security/Windows tests, synthetic E2E, disposable pilot, migration docs.

A later phase may run concurrently only when its dependencies and acceptance gates are satisfied. Do not let self-hosting create a circular delivery dependency.

## 9. Traceable acceptance catalog

The following IDs are the authoritative acceptance criteria. Each must be demonstrated by automated tests, durable evidence, or an explicitly marked unverified platform/provider limitation.

| ID | Acceptance criterion | Source trace |
|---|---|---|
| AC-01 | Reference audit records exact SHA, capabilities, limitations, retained requirements, additions, and unverifiable assumptions without modifying reference. | Original §3; supplemental §§10–20 |
| AC-02 | Project config, discovery inventory, migrations, validation, and portable templates work for existing projects. | Original §§4, 6, 14, 30 |
| AC-03 | Task schema and graph reject missing references/cycles and preserve typed dependencies, scopes, approvals, retries, and acceptance. | Original §§7, 15; supplemental §6 |
| AC-04 | Two simultaneous workers cannot claim one exclusive task; independent tasks can claim; fencing prevents stale publication. | Original §§11–12, 32 |
| AC-05 | Overlapping file/resource scopes are prevented or explicitly integrated; isolated worktrees are used and uncommitted work is preserved. | Original §§12, 27, 32 |
| AC-06 | State is transactional, auditable, backed up, migrated, integrity-checked, exportable/importable, and restart-safe. | Original §§14, 27, 32 |
| AC-07 | State transitions enforce actor permissions and never confuse implementation, verification, acceptance, or completion. | Original §15; supplemental §6 |
| AC-08 | Approved commands only execute with bounded args/scope/timeouts/retries/resources; unauthorized commands and traversal are rejected. | Original §§9–10, 25, 32 |
| AC-09 | Passing/failing/timed-out/interrupted/skipped checks generate truthful structured evidence; full logs persist; invalid evidence is not reused. | Original §§10, 22, 32 |
| AC-10 | Dependency-aware scheduler runs independent tasks, waits on prerequisites, continues unrelated streams, and dynamically limits parallelism. | Original §§7, 17, 32; supplemental §6 |
| AC-11 | Structured handoffs validate identity, generation, Git SHAs, changed scope, evidence, schema, and recovery data; stale handoffs fail. | Original §16, §32 |
| AC-12 | Mock, manual, and documented provider-independent adapter paths support provider switching without fabricated capabilities. | Original §§18–19, 27, 36; supplemental §4 |
| AC-13 | Autonomous cycle advances eligible verified work without routine owner prompts and pauses only on genuine blockers/authorization/limits. | Original §17, §32; supplemental §8 |
| AC-14 | Verification tiers, independent review, exact-checkpoint evidence reuse, and conservative CI impact plans work without bypassing required checks. | Original §§21–23, §32; supplemental §§6–8 |
| AC-15 | Central approval queue prevents agent self-authorization, reuses valid approvals, and restricts publishing, credentials, destructive, production, and financial actions. | Original §24, §32 |
| AC-16 | Secrets are redacted/protected, paths are safe, inherited environments are minimized, and repository content cannot override policy. | Original §25, §32 |
| AC-17 | CLI, PowerShell launchers, machine-readable output, dry-run mode, exit codes, status, recovery, and doctor workflows are documented and functional. | Original §§10, 28–30; supplemental §7 |
| AC-18 | Loopback dashboard distinguishes implementation progress from verified acceptance and does not replace CLI. | Original §29 |
| AC-19 | Observable resource/progress metrics distinguish measured results from projections and enforce configurable budgets/escalation. | Original §20, §33; supplemental §8 |
| AC-20 | Synthetic E2E project demonstrates parallel work, conflict, test failure, interruption recovery, usage limit, human decision, independent progress, and final integrated acceptance. | Original §§32, 36; supplemental §§7–8 |
| AC-21 | Full regression, concurrency stress, recovery, security, and platform tests are run; unsupported OS/provider behavior is marked unverified. | Original §§31–33, §36 |
| AC-22 | Installation, onboarding, recovery, migration from reference, provider switching, approval policy, limitations, exact SHA, and evidence are delivered. | Original §§30, 36–37; supplemental §§8–9 |
| AC-23 | Local-first fallback behavior classifies failures, avoids futile repeated methods, and uses authorized remote CI only when permitted. | Supplemental §§5, 6 |
| AC-24 | Progress enforcement detects planning-only/redundant/stalled work, missing interfaces/dependencies, and requires substantive checkpoints. | Supplemental §6 |
| AC-25 | Target V2 history is preserved; changes are made as normal commits and pushed only under explicit publication authorization. | Supplemental §§1, 2, 8; original §§24, 35, 37 |

## 10. Mandatory scenario suite

The test suite must include all original mandatory scenarios: concurrent claims; independent claims; overlapping scopes; incompatible resources; expired-claim recovery; stale-agent rejection; concurrent state integrity; dependency concurrency and blocking; graph validation; command success/failure/timeout/unauthorized/skipped; log retention; exact evidence attribution and reuse; crash/restart/no duplication; interrupted execution; usage-limit recovery; handoff replacement; dirty-worktree preservation; autonomous progression; approval pause; CI documentation/component/contract/lockfile/uncertain-impact cases; security/path/secrets/handoff/self-authorization cases; and the complete synthetic E2E project.

## 11. Contradictions, conflicts, and decisions

### D-01 — Remote publication versus conservative authorization

**Conflict:** The supplemental brief asks to commit and push verified checkpoints regularly and publish the finished repository; the original specification requires explicit authorization for remote PRs, protected merges, publishing, external providers, and other restricted operations.

**Decision:** Local implementation, commits, exact SHAs, and verification proceed autonomously. Remote push, PR creation, merge, or publication is prepared but not executed unless the applicable explicit authorization is available. This preserves the stronger safety gate while retaining the requested publication workflow as a documented final step. No force-push or history overwrite is allowed.

**Status:** Resolved conservatively; no blocking question.

### D-02 — Target repository history

**Finding:** Public target repository exists, is public, default branch `main`, and its only observed commit is `6a5843f8468f2eedb1799ec7b48416602051171a` (`docs: add project specification`). The local workspace has no `.git` directory.

**Decision:** Treat the public commit as the protected remote baseline. Before any authorized publication, fetch/clone or otherwise reconcile that baseline and preserve it through normal ancestry. Local work proceeds in this workspace without pretending it is already a clone.

**Status:** Resolved; remote mutation remains authorization-gated.

### D-03 — Reference repository audit availability

**Finding:** The requested public reference repository could not be retrieved from the available GitHub/API/raw endpoints during specification establishment; therefore its exact commit and implementation behavior are not independently verified yet.

**Decision:** Record this as an explicit audit limitation. Do not fabricate a SHA, capabilities, or retained tests. The audit phase must retry through the authorized GitHub integration or a provided local clone before claiming completion of AC-01.

**Status:** Open evidence limitation, not an implementation-design blocker.

### D-04 — Remote CI fallback

**Decision:** Local execution remains first choice. Remote CI is an authorized, policy-controlled fallback only when configured; its results are evidence with provenance and do not replace mandatory hosted checks unless project policy explicitly says they are equivalent.

**Status:** Resolved.

### D-05 — Dashboard timing

**Decision:** CLI and deterministic engine are delivery-critical. Dashboard work begins only after core state, execution, coordination, recovery, and acceptance paths are stable.

**Status:** Resolved by explicit original requirement.

## 12. Completion gate

The project is complete only when AC-01 through AC-25 are either demonstrated or explicitly marked unverified with a documented reason, and the harness exists as a working independent application with deterministic execution, safe coordination, structured handoffs, automatic eligible progression, human approval controls, interruption recovery, CI planning/evidence reuse, installation documentation, and reproducible E2E evidence.

A provider or operating-system feature not testable in the available environment is not claimed complete. Any remaining limitation is recorded in `docs/LIMITATIONS.md` and reflected in the final report.

## 13. Change control

Changes to this specification require a new version, a dated change entry, affected acceptance IDs, and an explanation of whether the change adds, clarifies, or supersedes a requirement. Implementation may not weaken an acceptance criterion without an explicit owner decision and recorded rationale.

### Version history

- **1.0.0 — 2026-12-18:** Consolidated the complete original specification and supplemental implementation brief before implementation; added traceability catalog and decisions D-01 through D-05.
