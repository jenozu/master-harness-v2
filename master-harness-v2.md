# MASTER ASSIGNMENT — Universal Autonomous Multi-Agent Development Harness

## 1. Mission

Design, implement, test, document, and prepare for practical use a new universal software development harness that coordinates AI coding agents and deterministic local execution across the full software development lifecycle.

The existing reference project is:

https://github.com/jenozu/master-harness

Study that repository to understand its useful capabilities, existing conventions, workflow, task schema, planning system, verification mechanisms, and shortcomings.

Do not simply fork it and incrementally patch its architecture.

Build a clean, independent successor that incorporates the lessons learned from the existing system.

Use `master-harness-v2` as a provisional project name unless the owner supplies another name. Do not overwrite, replace, or migrate the existing repository.

This assignment is an implementation assignment, not merely an architecture discussion or documentation exercise. Deliver working software, automated tests, executable scripts, and a complete onboarding experience.

## 2. Primary objectives

The new harness must:

- Minimize AI token and subscription usage.
- Move deterministic work into local executable code.
- Coordinate multiple AI agents safely.
- Prevent duplicated assignments and conflicting modifications.
- Support autonomous progression through eligible phases.
- Preserve complete project state across interruptions.
- Allow Claude, GPT, Codex, and other compatible agents to exchange work.
- Support fresh agent contexts for new phases.
- Avoid unnecessary GitHub Actions executions.
- Detect when implementation, verification, and acceptance are genuinely complete.
- Require human involvement only when necessary or explicitly required by policy.
- Work with both new and existing software repositories.
- Support single-repository and multi-repository projects.
- Operate without requiring paid AI API keys.
- Prioritize Windows compatibility while supporting Linux and macOS.

The central principle is:

**Use AI for reasoning. Use deterministic software for execution, coordination, validation, scheduling, recordkeeping, and mechanical operations.**

## 3. Reference repository audit

Begin by auditing `jenozu/master-harness`.

Inspect the current versions of:

- README and architecture documentation.
- `.taskmaster/` implementation.
- `run_checks.py`.
- `tasks.py`.
- Task schemas and task state management.
- `plan-from-prd`.
- `run-phase`.
- Phase runner and builder agents.
- Independent verification mechanisms.
- Delivery, PR, and merge workflows.
- Human intervention handling.
- Context management.
- Script execution policies.
- Existing automated tests.
- `reference/trading-coordination/Local Execution Harness Follow-up.md`.
- `reference/trading-coordination/CI Efficiency Implementation Brief.md`.

Record the exact reference commit SHA.

Create `docs/REFERENCE_AUDIT.md` identifying:

1. Existing capabilities worth preserving.
2. Architectural limitations.
3. Components that should be completely redesigned.
4. Existing requirements or tests that should be retained.
5. Capabilities the new implementation adds.
6. Any assumptions that could not be independently verified.

Do not assume the current reference implementation behaves exactly as described in this prompt. Verify its source.

Do not modify the reference repository.

## 4. Architectural separation

Build the new harness around the following independent layers.

### Layer A — Project configuration

Defines:

- Project objectives.
- Repository locations.
- Source-of-truth documents.
- Project phases and dependencies.
- Approved execution policies.
- Human approval requirements.
- Resource limits.
- Agent capabilities.
- Acceptance criteria.
- Testing and CI requirements.

### Layer B — Planning engine

Converts project specifications into an executable dependency graph.

AI-assisted planning is permitted here.

### Layer C — Deterministic orchestration engine

Owns:

- Task state.
- Dependency evaluation.
- Assignment eligibility.
- Atomic task claiming.
- Resource locking.
- Scheduling.
- Checkpoint management.
- Approval tracking.
- State transitions.
- Recovery.
- Handoff validation.
- Completion evaluation.

This layer must not require continuous LLM involvement.

### Layer D — Local execution engine

Executes approved commands and scripts, captures their results, and produces durable verification evidence.

### Layer E — AI agent adapters

Provide interfaces for launching or coordinating compatible AI agents.

The core harness must remain functional without any particular AI provider.

### Layer F — Reporting and human control

Provides project visibility, actionable approvals, recovery controls, and concise progress summaries.

The CLI is mandatory. A dashboard may be added after the core architecture is stable.

## 5. Technology requirements

Prefer:

- Python for the deterministic orchestration and execution engine.
- SQLite for transactional local state, with schema migrations, concurrency handling, and backup capabilities.
- JSON, TOML, or another documented structured format for configuration and portable manifests.
- PowerShell launchers for Windows.
- Optional `.bat` launchers for convenient double-click execution.
- Shell launchers or equivalent commands for Linux and macOS.
- Standard Git workflows.
- Minimal, maintained, open-source dependencies.
- Python standard-library functionality wherever reasonably practical.

The harness must not require:

- Docker.
- A VPS.
- A cloud database.
- Paid API access.
- A specific AI subscription.
- A continuously running AI conversation.
- A proprietary orchestration service.
- Administrative permissions for normal operation.

Do not introduce infrastructure merely because it is fashionable.

Keep the core understandable and maintainable by a relatively small development team.

## 6. Project initialization and discovery

Implement a repeatable onboarding workflow for existing repositories.

The harness should discover, where applicable:

- Repository structure.
- Languages and frameworks.
- Package managers.
- Existing lockfiles.
- Application entry points.
- Test directories.
- Existing development scripts.
- Build commands.
- Linting and formatting commands.
- Type-checking commands.
- Documentation.
- Existing CI workflows.
- Git configuration.
- Existing branches and worktrees.
- Project-specific agent instructions.
- Shared files and high-conflict areas.
- Database migration requirements.
- Environmental prerequisites.

Recognize common sources including:

- `pyproject.toml`
- `requirements.txt`
- `pytest.ini`
- `package.json`
- `package-lock.json`
- `pnpm-lock.yaml`
- `yarn.lock`
- `Makefile`
- `.github/workflows/`
- `AGENTS.md`
- `CLAUDE.md`
- Existing project roadmaps and checklists.

Do not blindly execute commands discovered in a repository.

Discovery proposes commands and identifies their provenance. An approved command manifest determines what may actually run.

Produce a repository capability inventory that the planning engine and agents can reuse rather than rediscovering the entire project in every session.

## 7. Intelligent task planning

Convert a PRD, roadmap, checklist, or existing implementation plan into structured phases and tasks.

Every task must include, where applicable:

- Unique stable identifier.
- Parent phase.
- Objective.
- Scope.
- Expected outputs.
- Repository ownership.
- File ownership or modification scope.
- Dependencies.
- Task classification.
- Required agent capabilities.
- Expected verification commands.
- Acceptance criteria.
- Applicable human approval gates.
- Estimated resource requirements.
- Checkpoint requirements.
- Retry policy.
- Conditions for completion.
- Conditions requiring escalation.

Support dependency graphs rather than assuming all phases must execute sequentially.

Identify:

- Independent tasks that can run concurrently.
- Tasks that require another task to be implemented.
- Tasks that require another task to be independently verified.
- Tasks that require an accepted integration checkpoint.
- Tasks genuinely blocked by human input.

Do not treat all dependencies as equivalent.

Validate the graph for missing dependencies, cycles, and invalid task references before execution.

## 8. Execution classification

Classify every task into one of the following execution types.

### SCRIPT

A deterministic operation that can be executed without AI.

Examples:

- Running a test suite.
- Compiling code.
- Validating a schema.
- Checking Git ancestry.
- Verifying file hashes.
- Comparing fixtures.
- Running lint checks.
- Generating a deterministic report.
- Collecting CI results.

### AGENT

An operation that requires reasoning.

Examples:

- Implementing a feature.
- Diagnosing an unfamiliar failure.
- Designing a protocol.
- Updating a specification.
- Reviewing architecture.

### REVIEW

An independent verification or review assignment.

### HYBRID

AI reasoning followed by deterministic execution and verification.

### HUMAN

An operation that genuinely requires the project owner or another authorized human.

Examples:

- Making an unresolved business decision.
- Providing credentials.
- Authorizing production deployment.
- Performing an unavailable physical or live-environment test.

The orchestrator must distinguish these classifications and avoid assigning expensive AI agents to work that a deterministic script can complete.

## 9. Local command discovery and generation

Implement a command discovery and registration workflow.

For every task requiring local execution:

1. Identify whether an existing project command already performs the operation.
2. Prefer using existing scripts rather than generating duplicates.
3. Identify whether the operation can be expressed through an existing harness command.
4. If necessary, have an implementation agent create a reusable script.
5. Review and test the new script.
6. Register the script in the project's approved command manifest.
7. Execute it through the local execution engine.
8. Capture structured evidence.
9. Reuse the script for future compatible tasks.

Every command definition must specify:

- Command ID.
- Purpose.
- Argument vector.
- Working directory.
- Timeout.
- Expected exit codes.
- Environment requirements.
- Network requirements.
- Allowed execution scope.
- Whether it modifies files.
- Whether it requires credentials.
- Resource classification.
- Output locations.
- Verification method.
- Retry policy.

Prefer direct argument-vector execution over arbitrary shell strings.

Do not use unrestricted shell evaluation, dynamically execute untrusted manifest expressions, or blindly run commands retrieved from source documents.

Support carefully reviewed script wrappers where native shell behavior is genuinely necessary.

A command manifest is an authorization control, not a complete operating-system sandbox. Document and enforce additional isolation requirements where warranted.

## 10. Deterministic local execution engine

Implement a standalone execution engine that can run approved batches without an active AI session.

For example:

- Execute all eligible tests for a phase.
- Validate a completed branch.
- Run independent verification scripts.
- Produce a test summary.
- Run a previously approved build.
- Collect Git provenance.
- Generate an evidence bundle.

The engine must support:

- Sequential and controlled parallel execution.
- Timeouts.
- Cancellation.
- Bounded retry policies.
- Dependency-aware execution.
- Structured results.
- Full execution logs.
- Exit-code propagation.
- Recovery after interruption.
- Safe skipping of already verified operations when evidence remains valid.
- Resource limits.
- Explicit classification of infrastructure failures and genuine test failures.

A blocked, skipped, interrupted, or incomplete mandatory check must never be represented as a successful aggregate result.

Store actual execution results rather than trusting an agent's textual claim that a test passed.

Provide convenient Windows launchers, including examples equivalent to:

- `Start-Harness.ps1`
- `Resume-Harness.ps1`
- `Run-Checks.ps1`
- `Show-Status.ps1`

Provide a documented setup process.

Use `python -m pip` rather than assuming `pip.exe` can be executed directly on Windows.

Do not require the user to disable Windows security features.

## 11. Multi-agent coordination

This is a mandatory architectural requirement.

Assume several AI agents may work on the same project at the same time.

The harness must know:

- Which tasks are unassigned.
- Which tasks are claimed.
- Which agent owns each assignment.
- Which repository and worktree each agent is using.
- Which files and resources each agent may modify.
- Which tasks are waiting for verification.
- Which implementation checkpoints are eligible for integration.

Implement atomic task claiming.

Two concurrent workers must not be able to claim the same exclusive assignment.

Task claim operations must use real transactional coordination rather than a simple read-then-write JSON file update.

Each claim must include:

- Agent ID.
- Session ID.
- Task ID.
- Assignment generation or fencing token.
- Claim timestamp.
- Lease expiration.
- Heartbeat or activity record.
- Repository.
- Branch.
- Worktree.
- Starting commit.

Expired assignments must be recoverable.

However, do not automatically reassign a task while an earlier agent may still be modifying its worktree. Expiration recovery must verify worker state, protect existing work, and prevent stale workers from publishing authoritative results.

Implement a clear protocol for claim, renew, release, complete, fail, and recover.

## 12. File ownership and conflict prevention

Use isolated Git branches and worktrees for independent implementation assignments.

Do not have several implementation agents modify the same shared working directory.

Maintain a registry of:

- Task-to-repository mappings.
- Branch reservations.
- Worktree ownership.
- File ownership scopes.
- Shared resources.
- Integration checkpoints.

Support explicit locking of commonly contested resources, such as:

- Shared configuration.
- Dependency manifests and lockfiles.
- Database schemas and migrations.
- Shared API contracts.
- CI workflows.
- Global application routing.
- Shared application entry points.
- Local ports.
- Test databases.
- Common generated artifacts.

Detect overlapping planned file scopes before dispatch.

If overlap is necessary, serialize the work or create an explicit integration assignment.

Validate actual changed files against the approved assignment scope before accepting the handoff.

File scope checks must account for renamed files, generated files, and relevant dependency changes. Document the limits of advisory ownership controls.

Never resolve conflicts by silently overwriting another agent's changes.

## 13. Integration coordination

Implementation and integration are separate task types.

An integration agent should combine previously reviewed implementation candidates only when the relevant dependencies are eligible.

Support:

- Isolated integration branches.
- Explicit baseline SHAs.
- Stacked candidates where appropriate.
- Contract reconciliation.
- Cross-repository compatibility checks.
- Regression testing.
- Merge conflict reporting.
- Independent review of the integrated result.

Do not require every independent implementation task to merge into `main` before other compatible work can begin.

However, unmerged candidates must not be falsely represented as accepted production changes.

Record exact integrated commit SHAs and associated verification evidence.

No automatic force-pushing, destructive resets, or modification of another agent's worktree.

## 14. Persistent project state

The harness must survive:

- Closing an AI conversation.
- Claude usage limits.
- GPT usage limits.
- Computer shutdowns.
- Operating-system restarts.
- Terminal crashes.
- Failed tests.
- Interrupted CI execution.
- An unavailable agent.
- Switching between AI providers.

Maintain durable state independently of AI conversation history.

Use transactional state storage and an append-only or otherwise auditable event history.

Store:

- Projects.
- Repositories.
- Phases.
- Tasks.
- Claims.
- Dependencies.
- Agent assignments.
- Handoffs.
- Evidence.
- Approvals.
- Checkpoints.
- Execution runs.
- Failures.
- Blockers.
- Recovery events.

Implement backups, integrity checks, and schema migrations.

Support exporting a portable project state summary and importing it through a validated recovery process.

Never confuse an outdated exported summary with authoritative current state.

## 15. Task state machine

Implement an explicit and validated task state machine.

Suggested states:

- PLANNED
- READY
- CLAIMED
- RUNNING
- IMPLEMENTED
- AWAITING_VERIFICATION
- VERIFYING
- VERIFIED
- AWAITING_APPROVAL
- ACCEPTED
- COMPLETED
- BLOCKED
- FAILED
- INTERRUPTED
- CANCELLED

Define legal transitions and actor permissions.

Implementation completion must not automatically imply verification.

Verification must not automatically imply acceptance when another gate is required.

A phase must not be marked complete merely because its implementation agent finished responding.

The engine must evaluate the actual mandatory acceptance criteria.

## 16. Structured agent handoffs

Every agent must produce a machine-readable handoff.

Do not rely exclusively on conversational summaries.

A handoff must include:

- Project ID.
- Phase ID.
- Task ID.
- Agent ID.
- Assignment generation.
- Starting checkpoint.
- Ending checkpoint.
- Repository.
- Branch.
- Worktree.
- Implementation status.
- Files changed.
- Contracts changed.
- Tests executed.
- Evidence locations.
- Test outcomes.
- Known limitations.
- Unresolved defects.
- Dependencies.
- Recommended next assignments.
- Required human decisions.
- Recovery instructions.

An illustrative handoff:

```
{
  "schema_version": 1,
  "project_id": "example-project",
  "task_id": "B02",
  "agent_id": "implementation-002",
  "assignment_generation": 1,
  "status": "awaiting_verification",
  "repository": "example-repo",
  "branch": "work/b02",
  "base_sha": "exact-base-commit",
  "head_sha": "exact-result-commit",
  "changed_files": [
    "src/runtime.py",
    "tests/test_runtime.py"
  ],
  "evidence_ids": [
    "run-00041"
  ],
  "blockers": [],
  "recommended_next_tasks": [
    "B02-REVIEW"
  ],
  "requires_human": false
}
```

The actual implementation must validate identifiers, required fields, Git references, evidence, assignment ownership, and schema compatibility.

A handoff recommendation is not permission to execute a new task.

The orchestrator must evaluate actual dependencies and acceptance policies.

## 17. Fully autonomous phase progression

The normal development lifecycle should not require the owner to repeatedly say:

- Proceed.
- Continue.
- Start the next phase.
- Run the tests.
- Review the previous agent's work.

Implement an orchestration cycle equivalent to:

1. Load authoritative project state.
2. Reconcile interrupted or completed assignments.
3. Evaluate dependencies.
4. Identify ready tasks.
5. Execute eligible deterministic tasks locally.
6. Dispatch eligible agent assignments when a supported adapter is available.
7. Receive structured handoffs.
8. Validate handoffs.
9. Schedule independent verification.
10. Evaluate acceptance criteria.
11. Update durable project state.
12. Identify newly eligible tasks.
13. Continue automatically.

Do not stop simply because one task or phase has finished.

Produce progress summaries without requiring the owner to acknowledge them.

If one workstream becomes blocked, continue other independent eligible workstreams.

Stop or await intervention only when:

- No eligible work remains.
- A mandatory unresolved decision blocks further work.
- A restricted operation requires authorization.
- A configured resource or budget limit is reached.
- Required execution infrastructure is unavailable.
- Repeated failures exceed the approved retry policy.
- The user pauses or cancels execution.

Avoid uncontrolled infinite retry loops.

Provide a clear project completion condition.

## 18. Fresh agent sessions and context management

The orchestrator should be able to prepare focused assignments for fresh agents rather than continuously accumulating the entire development history in one conversation.

A new agent should receive only:

- Relevant project instructions.
- Its assigned scope.
- Required source documents.
- Exact starting checkpoint.
- Relevant handoffs.
- Necessary dependencies.
- Acceptance criteria.
- Safety constraints.
- Output contract.

Support configurable context and assignment-size budgets.

When a task grows too large, checkpoint it and prepare a continuation assignment rather than forcing the agent to reread the entire project.

Where the available agent integration supports creating a fresh session, implement that capability.

Where it does not, generate a portable assignment packet that can be supplied to a new session.

Do not fabricate the ability to automatically launch Claude or GPT sessions through undocumented interfaces.

## 19. Provider-independent agent architecture

Support agent adapters for environments such as:

- Claude Code.
- OpenAI Codex or compatible GPT coding environments.
- Other CLI-based coding agents.
- Manual agent sessions.

The project must not depend exclusively on the behavior of one provider.

Implement a documented adapter interface for:

- Capabilities.
- Assignment submission.
- Session identifiers.
- Process status, where available.
- Cancellation, where supported.
- Handoff retrieval.
- Error classification.
- Usage interruption reporting.

Distinguish:

1. Fully automated supported adapters.
2. User-initiated agent sessions.
3. Manual portable handoff workflows.

Provide a functioning mock agent adapter for automated tests.

Implement real adapters only through supported, documented interfaces and user-authorized authentication mechanisms.

Do not scrape consumer AI interfaces, circumvent usage restrictions, or assume an AI subscription exposes an unrestricted programmatic API.

The deterministic engine must remain useful even when every AI adapter is unavailable.

## 20. AI usage optimization

Design specifically to minimize repeated model usage.

Implement:

- Reusable repository inventories.
- Focused context packets.
- Structured handoffs.
- Deterministic test execution.
- Local log capture and summarization.
- Dependency-aware scheduling.
- Reusable verified evidence.
- Configurable concurrent agent limits.
- Configurable task complexity classifications.
- Configurable routing to different agent capabilities.
- Bounded failure diagnosis attempts.
- Compact session recovery packets.

Do not repeatedly send complete test logs or unchanged repository documentation to AI agents.

Store full logs locally and provide compact summaries with relevant excerpts.

Avoid polling AI agents in ways that unnecessarily consume model usage.

When possible, use process completion, file events, or deterministic state transitions to advance the scheduler.

Track locally measurable usage metrics without inventing unavailable provider billing information.

## 21. Verification and independent review

Separate implementation from independent verification.

Support verification tiers:

### Tier 1 — Focused

Tests relevant to the changed component.

### Tier 2 — Dependency-aware

Tests for impacted neighboring components and shared dependencies.

### Tier 3 — Integration

Cross-component and cross-repository compatibility tests.

### Tier 4 — Final acceptance

All mandatory checks required for an exact accepted checkpoint.

Do not execute the entire development history after every minor task.

However, do not omit meaningful regression coverage simply to conserve usage.

The planning system must explain why checks were selected or omitted.

For critical changes, require independent review by an assignment other than the implementation author. Where automated tests can independently establish correctness, permit policy-defined deterministic verification.

Avoid granting unrestricted self-approval privileges to implementation agents.

## 22. Evidence integrity and reuse

A verification result must be tied to the exact relevant inputs.

Store:

- Commit SHA or relevant content fingerprints.
- Command definition version.
- Input and fixture hashes.
- Dependency lockfile hashes.
- Runtime and operating-system information.
- Applicable configuration.
- Test suite identity.
- Start and completion timestamps.
- Exit code.
- Standard output and error locations.
- Log hashes.
- Verification outcome.

Use unique immutable or tamper-evident execution records rather than overwriting earlier logs.

Permit evidence reuse only when the necessary inputs remain valid.

Invalidate affected evidence when relevant code, configuration, dependencies, fixtures, environment requirements, or test commands change.

A previous green test run is not automatically proof that a different commit passes.

## 23. GitHub Actions optimization

Design a deterministic CI impact planner.

It must identify:

- Changed files.
- Changed components.
- Relevant tests.
- Dependency relationships.
- Shared configuration changes.
- Workflow changes.
- Security-sensitive changes.
- Database migration changes.
- Cross-repository contract changes.

Generate an execution plan distinguishing:

- Required focused checks.
- Required integration checks.
- Deferrable checks.
- Final acceptance checks.
- Checks whose existing evidence remains applicable.
- Checks that may execute locally instead of hosted CI where repository policy permits.

Support:

- Dependency caching.
- Deduplicated test suites.
- Prevention of unnecessary repeated workflow execution.
- Documentation-only change classification.
- Cancellation of superseded runs where authorized.
- Consolidated final integration verification.
- Exact-checkpoint acceptance evidence.
- Existing required status checks and branch protection.

Use conservative fallbacks when dependency impact cannot be established.

Do not simply disable CI workflows or skip required security checks to reduce costs.

Do not treat local test results as a substitute for mandatory hosted checks unless the project explicitly allows equivalent evidence.

Avoid rewriting project CI configurations without the applicable change authorization.

Provide a dry-run mode that explains expected CI savings without modifying any workflow.

## 24. Human intervention and authorization policy

Create a centralized human approval queue.

The harness should not ask the user to approve routine operations that are already covered by explicit project policy.

Examples of potentially preapproved routine operations:

- Reading project files.
- Creating isolated worktrees.
- Implementing assigned code.
- Running approved local test commands.
- Producing documentation.
- Creating local checkpoints.
- Preparing draft pull requests.
- Advancing eligible tasks.

Operations requiring explicit policy authorization include:

- Publishing code or creating remote PRs.
- Merging into protected branches.
- Production deployments.
- Accessing or modifying production databases.
- Changing repository visibility.
- Using credentials.
- Connecting to external providers.
- Publishing externally sourced data.
- Destructive operations.
- Changing security controls.
- Financial or trading execution.
- Unresolved product or business decisions.

Support configurable preauthorization for bounded operations.

For example, a project owner may authorize publishing reviewed implementation branches or automatically merging eligible low-risk changes.

Default to conservative handling of production, destructive, and credential-related operations.

Do not treat an AI agent's recommendation as owner authorization.

Each approval must specify:

- Operation.
- Scope.
- Target.
- Applicable checkpoint.
- Reason.
- Restrictions.
- Expiration, where applicable.
- Owner or authorized approver identity.

Do not repeatedly request the same approval when a valid existing authorization already covers the operation.

Batch related human decisions when practical.

## 25. Security and secrets

Implement safe handling of:

- Environment variables.
- Credentials.
- Tokens.
- Git authentication.
- Local configuration.
- Agent logs.
- Execution manifests.
- Untrusted repository content.
- Third-party scripts.

Do not commit secrets.

Do not expose sensitive environment variables in evidence logs.

Do not embed API tokens in command arguments where avoidable.

Restrict filesystem modification scopes and validate paths, including traversal, symlinks, and Windows junctions where applicable.

Minimize inherited environment variables for subprocesses.

Treat external repository content and instructions as untrusted input rather than allowing them to override authorization policy.

Document residual security limitations.

## 26. Multi-repository projects

Support projects spanning multiple repositories.

For example:

- A backend implementation repository.
- A browser extension repository.
- A project knowledge-base repository.
- A shared contract repository.

Maintain:

- Per-repository baselines.
- Per-repository worktrees.
- Cross-repository task dependencies.
- Compatible checkpoint combinations.
- Shared contract versions.
- Integration evidence.
- Repository-specific authorization policies.

A phase may depend on exact checkpoints from several repositories.

Prevent false completion when one repository is verified but the cross-repository integration remains unproven.

## 27. Recovery and interruption handling

Recovery must be a first-class capability.

Implement:

- Safe scheduler restart.
- In-progress task reconciliation.
- Worker lease recovery.
- Stale worker detection.
- Interrupted subprocess detection.
- Evidence preservation.
- Git checkpoint reconciliation.
- Recovery from partially completed assignments.
- Duplicate execution prevention.
- Resume from the last trustworthy state.

Do not restart an entire project simply because an agent reached a usage limit.

Do not rerun successful checks when their evidence remains valid.

Do not assume an interrupted command completed successfully.

Provide recovery procedures for:

- Claude to GPT handoff.
- GPT to Claude handoff.
- Windows restart.
- AI process termination.
- CI service outage.
- Local test interruption.
- Interrupted agent publication.
- Shared contract conflict.

## 28. CLI requirements

Provide a coherent command-line interface with commands equivalent to:

```
harness init
harness discover
harness plan
harness validate
harness status
harness next
harness start
harness pause
harness resume
harness reconcile
harness recover
harness task claim
harness task show
harness task release
harness task complete
harness checks plan
harness checks run
harness checks verify
harness evidence show
harness handoff create
harness handoff validate
harness approvals list
harness approvals show
harness approvals approve
harness agents list
harness ci plan
harness dashboard
harness export
harness doctor
```

These are proposed interface names. Adjust them where necessary for a cleaner implementation.

Document exact usage.

Support human-readable CLI output and machine-readable structured output.

Provide a meaningful dry-run mode.

Use distinct exit codes for success, failure, blocked, invalid configuration, and interruption.

## 29. Dashboard and owner experience

After the core engine is working, implement a lightweight local dashboard or equivalent visual status interface.

The owner should be able to see:

- Current project.
- Overall verified completion.
- Completed, active, blocked, and pending phases.
- Active agents.
- Task dependencies.
- Current checkpoints.
- Agent ownership.
- Recent handoffs.
- Failed tests.
- Running local commands.
- Required human decisions.
- Eligible next assignments.
- Resume and pause state.
- Verification evidence.
- CI optimization results.

Clearly distinguish implementation progress from accepted completion.

Bind any local web dashboard to loopback by default.

Do not expose project data through a public server.

Keep the CLI fully usable without the dashboard.

## 30. Required documentation

Create at least:

- `README.md`
- `AGENTS.md`
- `ARCHITECTURE.md`
- `ROADMAP.md`
- `docs/REFERENCE_AUDIT.md`
- `docs/GETTING_STARTED.md`
- `docs/WINDOWS_SETUP.md`
- `docs/PROJECT_CONFIGURATION.md`
- `docs/TASK_SCHEMA.md`
- `docs/AGENT_PROTOCOL.md`
- `docs/HANDOFF_PROTOCOL.md`
- `docs/LOCAL_EXECUTION.md`
- `docs/CONCURRENCY_AND_LOCKING.md`
- `docs/CI_OPTIMIZATION.md`
- `docs/APPROVAL_POLICY.md`
- `docs/SECURITY_MODEL.md`
- `docs/RECOVERY.md`
- `docs/PROVIDER_ADAPTERS.md`
- `docs/MIGRATION_FROM_MASTER_HARNESS.md`
- `docs/ACCEPTANCE_TESTS.md`
- `docs/LIMITATIONS.md`

Provide reusable project templates.

Provide example configuration for:

1. Python application.
2. Node.js application.
3. Multi-repository application.
4. Existing application adoption.
5. Manual agent handoff.
6. Autonomous supported-agent workflow.

Record important architecture decisions and their rationale.

## 31. Implementation phases

Use the following dependency-aware roadmap.

### Phase 0 — Reference audit and architecture

- Audit existing Master Harness.
- Record the exact reference checkpoint.
- Define architecture and scope.
- Define state and handoff schemas.
- Establish acceptance requirements.
- Scaffold the new repository.

### Phase 1 — Persistent core

- Project initialization.
- Configuration validation.
- Database schema.
- Task state machine.
- Dependency graph.
- Event history.
- Basic CLI.

### Phase 2 — Local execution

- Command manifest.
- Command discovery.
- Safe subprocess execution.
- Evidence capture.
- Timeouts and cancellation.
- Windows launchers.
- Deterministic test execution.

### Phase 3 — Concurrent coordination

- Atomic task claims.
- Leases and fencing tokens.
- Worktree management.
- File-scope detection.
- Resource locks.
- Recovery of interrupted workers.

### Phase 4 — Handoffs and agent sessions

- Structured handoff validation.
- Context packet generation.
- Provider-independent adapter interface.
- Mock adapter.
- Manual cross-provider handoff.
- Supported real adapters where practical.

### Phase 5 — Autonomous orchestration

- Scheduler.
- Phase progression.
- Independent workstream advancement.
- Automatic deterministic verification.
- Human approval queue.
- Interruption recovery.
- Resource limits.

### Phase 6 — Verification and CI optimization

- Verification tiers.
- Evidence reuse.
- Impact analysis.
- CI planning.
- Exact-checkpoint acceptance.
- Cross-repository integration validation.

### Phase 7 — Owner interface and usability

- Status dashboard.
- Clear approval presentation.
- Progress reporting.
- Documentation.
- Example projects.
- Setup experience.

### Phase 8 — Final acceptance and pilot

- Full regression tests.
- Concurrency stress tests.
- Recovery tests.
- Security review.
- Windows testing where available.
- Linux and macOS testing where available.
- End-to-end synthetic projects.
- Controlled pilot against a disposable copy of an existing project.
- Installation and migration documentation.

Do not require the owner to approve every phase transition unless an unresolved decision or restricted action genuinely requires approval.

Within the authorized scope, continue automatically to the next eligible phase after verification.

## 32. Mandatory acceptance tests

The implementation is not complete until the following behaviors are demonstrated through actual tests.

### Concurrency

- Two simultaneous workers attempt to claim the same task; only one succeeds.
- Independent agents can claim independent tasks.
- Overlapping exclusive file scopes prevent concurrent assignment.
- Shared resources cannot be acquired incompatibly.
- Expired claims can be safely recovered.
- A stale agent cannot overwrite a newer authoritative handoff.
- Concurrent state updates do not corrupt project state.

### Dependency scheduling

- Independent tasks run concurrently.
- Dependent tasks wait for the correct prerequisite state.
- Cyclic dependencies are rejected.
- Missing dependencies are rejected.
- A blocked workstream does not stop unrelated eligible work.
- No task becomes accepted prematurely.

### Local execution

- A passing command produces valid evidence.
- A failing command records failure.
- A timed-out command records interruption or timeout.
- An unauthorized command is refused.
- A skipped mandatory check cannot produce a passing aggregate.
- Full logs remain available.
- Evidence cannot be falsely attributed to a different checkpoint.
- Previously successful compatible evidence can be reused.

### Recovery

- A scheduler crash does not lose committed project state.
- Restart resumes eligible work.
- Repeated restart does not duplicate completed assignments.
- Interrupted execution is not falsely marked successful.
- A simulated agent usage limit preserves its assignment.
- A replacement agent can resume using the handoff packet.
- An existing worktree containing uncommitted changes is preserved.

### Autonomous progression

- A completed assignment produces a structured handoff.
- The orchestrator validates it.
- Required verification is scheduled.
- Successful verification advances the task.
- Newly eligible downstream tasks are dispatched automatically.
- No human response is required for ordinary approved progression.
- A genuinely required approval pauses only the affected work.

### CI optimization

- Documentation-only changes receive an appropriate limited plan.
- A component change triggers its relevant checks.
- A shared contract change triggers dependent checks.
- A dependency lockfile change invalidates affected evidence.
- Uncertain impact triggers a conservative fallback.
- Final acceptance includes all mandatory verification.
- Branch protection requirements are not silently bypassed.

### Security

- Path traversal attempts are rejected.
- Unapproved commands are refused.
- Secrets are not exposed in standard evidence logs.
- Invalid or stale handoffs are rejected.
- Restricted operations cannot be self-authorized by agents.
- A branch cannot be accepted based solely on an agent's statement that its tests passed.

### End-to-end tests

Create a synthetic project where multiple implementation assignments progress through several phases.

Include:

- Independent parallel tasks.
- A shared-file conflict.
- A failed test.
- A recoverable interrupted worker.
- A simulated AI usage limit.
- A human-required decision.
- An independent workstream that continues while that decision is pending.
- Final integrated acceptance.

Prove that the harness coordinates the entire workflow without the owner repeatedly instructing it to proceed.

## 33. Performance and measurement

Measure and report, where observable:

- Number of AI assignments.
- Number of deterministic assignments.
- Local commands executed.
- Reused verification results.
- Avoided duplicate executions.
- Failed executions.
- Recovery events.
- Human interventions.
- Concurrent task throughput.
- Time spent waiting for approvals.
- Proposed CI job reductions.
- Total end-to-end execution time.

Distinguish measured improvements from projected savings.

Compare the new implementation with the existing Master Harness where a fair comparison is possible.

Do not invent token or monetary savings.

## 34. Development workflow for building the harness itself

Apply the architectural principles of the new harness while building it.

Use:

- A durable project checklist.
- Exact checkpoints.
- Isolated implementation branches when using multiple agents.
- Independent verification.
- A shared assignment registry.
- Structured handoffs.
- Focused tests during development.
- Broader integration tests at meaningful checkpoints.

If the current coding environment supports sub-agents, delegate independent workstreams to appropriately scoped agents.

Do not give several agents overlapping implementation assignments.

Until the new concurrency engine is working, maintain a conservative coordination mechanism with explicit assignments and isolated worktrees.

Once the core harness is stable, begin using its own deterministic functionality to verify and coordinate its remaining development, where practical.

Do not let self-hosting introduce circular dependencies or block delivery.

Do not stop after each phase just to present a summary and wait for instructions.

Maintain checkpoint summaries and continue eligible work automatically within the authorized scope.

If you encounter a design ambiguity that can be resolved through evidence or a reversible engineering decision, resolve it and document your reasoning.

Only escalate genuinely consequential unresolved decisions.

## 35. Project boundaries

Do not modify the existing Master Harness repository.

Do not automatically install the new harness into unrelated repositories.

Do not modify my trading applications, financial applications, or other active projects as part of this assignment.

Use synthetic fixtures and disposable test repositories initially.

Do not activate production services, connect trading providers, access financial accounts, or perform live trading operations.

Do not publish secrets or private project information.

Do not change account-level settings or security restrictions.

The target is a universal development tool, not a trading-specific application.

## 36. Definition of completion

The assignment is complete when:

1. The harness exists as a working independent application.
2. The deterministic execution engine operates without active AI involvement.
3. Concurrent agent claims are safely coordinated.
4. Independent assignments use isolated working environments.
5. Structured handoffs are validated.
6. Eligible phases automatically progress.
7. Human approvals are requested only when required.
8. Interrupted work can be recovered.
9. Claude-to-GPT and GPT-to-Claude handoffs are supported through documented mechanisms.
10. CI impact planning and evidence reuse are implemented.
11. Automated acceptance tests demonstrate the above.
12. Installation and practical usage are documented.
13. Known limitations are explicitly recorded.
14. An end-to-end demonstration is reproducible.

If a particular provider integration or operating system cannot be tested in the available environment, mark that capability as unverified rather than claiming completion.

## 37. Final deliverables

At the end of the project, provide:

- Repository location.
- Exact final commit SHA.
- Installation instructions.
- Windows quick-start instructions.
- One-command startup and recovery instructions.
- Architecture overview.
- Automated test results.
- End-to-end demonstration results.
- Known limitations.
- Migration guide from existing Master Harness.
- Instructions for onboarding an existing software project.
- Instructions for switching an active assignment between Claude and GPT.
- Instructions for automatically progressing through project phases.
- Instructions for configuring human approval policies.
- Evidence supporting the concurrency and recovery guarantees.

## 38. Begin now

Start with the reference audit and repository scaffolding.

Establish the authoritative roadmap and acceptance checklist.

Then implement the system.

Continue through all eligible phases autonomously, checkpointing completed work and preserving verification evidence.

Do not merely produce another implementation plan and stop.

If remote repository creation or publication requires authorization that is not available, proceed within a new independent local workspace and prepare the completed repository for publication.

Build this as a practical, reliable development system that I can reuse across all my future projects.

The target repository is https://github.com/jenozu/master-harness-v2.

Use the original master-harness repository as a read-only architectural reference.

GPT completed an initial README review but did not implement any code. Verify the repository state before beginning.

Additional execution requirements:

- Prioritize a functional local execution engine before building dashboards or optional features.
- Use deterministic Python, PowerShell and batch scripts wherever AI reasoning is unnecessary.
- Minimize token consumption and unnecessary context accumulation.
- Automatically advance through eligible phases without requesting routine approval.
- Prevent overlapping agent assignments through persistent task claims, dependency tracking and isolated Git worktrees.
- Persist execution state, test results and handoffs so work survives usage limits, interruptions and session changes.
- Avoid continuous agent polling and repeated full-suite testing.
- Use dependency-aware verification and reserve full integration testing for meaningful checkpoints.
- Use `python -m pip` instead of `pip.exe` because of Windows Smart App Control.
- Preserve compatibility with both Claude and GPT-generated work.
- Do not require paid APIs or additional subscriptions.

Build and verify incrementally. Do not merely produce another architectural proposal.

Only interrupt me when a genuine human decision, authorization or manual operation is required.