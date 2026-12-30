# Proposed platform architecture

**Status: proposal.** Nothing here beyond the "exists in V2.0" column is implemented or authorized. V2.0
behaviour is described in [ARCHITECTURE.md](../../ARCHITECTURE.md). Sequencing is in
[FUTURE_IMPLEMENTATIONS.md](../FUTURE_IMPLEMENTATIONS.md).

## Vision

A general-purpose, provider-agnostic, requirements-driven AI orchestration platform: it interprets a clear
PRD, statement of work or structured objective and coordinates the agents, tools, workflows and verification
needed to deliver the outcome.

**Define the objective. Orchestrate the intelligence. Verify the outcome.**

Target domains: software development, AI-powered applications, business process automation, workflow
automation, research and knowledge retrieval, data analysis and business intelligence, document processing,
specialized agent creation, and other domains through extensible capabilities.

### Operating principles

1. **Deterministic software wherever possible, AI intelligence wherever necessary.** Scheduling, permissions,
   state, evidence and acceptance stay in ordinary code.
2. **Block rather than pretend.** A missing capability, insufficient permission, ambiguous requirement or
   unverifiable outcome is reported as such. It never becomes "complete".
3. **A requirements document grants nothing.** Permissions come from the owner, separately.
4. **One authority.** However many agents or runtimes take part, one core owns state and acceptance.

## The twelve components

"Seed" means V2.0 has something narrower that the component could grow from.

| # | Component | Exists in V2.0 | Gap to close | Depends on |
|---|---|---|---|---|
| 1 | Requirements interpretation interface | Seed: `harness plan packet PRD.md` writes an assignment for a planning agent; `plan import` drafts HUMAN tasks from a checklist | Structured requirement records, ambiguity reporting, owner confirmation | 4 |
| 2 | Planning and task decomposition engine | Seed: validated task graph, typed dependencies, cycle and scope checks | The decomposition itself; requirement-to-task traceability | 1 |
| 3 | Dynamic agent and harness composition engine | Seed: routing by `complexity` and `capabilities`; budgeted context packets | Selecting roles, models, tools, permissions and budgets per task | 2, 5, 11 |
| 4 | Universal orchestration core | Implemented for Git repositories: claims, fencing, leases, locks, state machine, recovery | Remove Git and source-code assumptions from the core | none |
| 5 | Component and capability registry | Seed: signed command manifest, adapter configuration | Typed, versioned component contracts | 4 |
| 6 | Domain-specific execution modules | Software only | A module interface: checkpoint, scope, artifact and verifier types | 4, 5 |
| 7 | Provider and tool integration layer | Seed: manual, mock and process adapters | Tool protocols, direct inference, local models | 5, 11 |
| 8 | Knowledge retrieval and context management | Seed: size-budgeted packets with dependency handoffs | Indexing, retrieval, provenance | 5 |
| 9 | Independent verification and evaluation engine | Implemented for command checks and agent review | Non-exit-code verifiers with stated confidence | 4, 6 |
| 10 | Performance analytics and observability | Seed: event log, local counts and wall time | Standard metrics, traces, benchmark runner | 4 |
| 11 | Security, governance and authorization | Implemented within restricted scope: signed trust and approvals | Isolation, capability-scoped permissions, network policy everywhere | none |
| 12 | Deliverable generation and reporting | Seed: status, dashboard, export, reports | Deliverable manifests tied to requirements and evidence | 2, 9 |

```mermaid
flowchart TB
  IN[PRD, statement of work or objective] -.-> C1
  C1[1 Requirements interpretation]:::partial -.-> C2[2 Planning and decomposition]:::partial
  C2 -.-> C3[3 Agent and harness composition]:::partial
  C3 -.-> C4
  C4[4 Orchestration core]:::current
  C5[5 Component registry]:::partial -.-> C3
  C6[6 Domain modules]:::proposed -.-> C4
  C4 --> C7[7 Provider and tool integration]:::partial
  C8[8 Knowledge and context]:::partial --> C7
  C4 --> C9[9 Verification and evaluation]:::current
  C4 -.-> C10[10 Analytics and observability]:::partial
  C11[11 Security and authorization]:::current --> C4
  C9 -.-> C12[12 Deliverables and reporting]:::partial
  classDef current fill:#1b5e20,stroke:#1b5e20,color:#ffffff
  classDef partial fill:#f9e79f,stroke:#9a7d0a,color:#000000
  classDef proposed fill:#ffffff,stroke:#555555,color:#000000,stroke-dasharray: 5 5
```

Green: implemented in V2.0 (software scope). Yellow: V2.0 has only a narrow form; the full component is
proposed. White, dashed border: proposed, with no V2.0 equivalent (software behaviour is built into the core,
not a module).

## What V2.0 already provides, and what ties it to software

Reusable as they stand or nearly so: the task state machine, dependency graph, transactional claims and
fencing, resource reservations, event log, signed approvals, recovery, and the rule that only the
orchestrator accepts work.

Tied to software development today:

| V2.0 assumption | Domain-neutral concept needed |
|---|---|
| A checkpoint is a Git commit | An immutable, content-addressed snapshot of inputs and outputs |
| Scope is a set of file globs | A resource scope: records, documents, endpoints, datasets |
| Verification is a command's exit code | Typed verifiers: deterministic check, evaluator with threshold, human review |
| Changes are a Git diff | A change set the domain module can compute and the core can compare |
| Nothing has external side effects (the harness never pushes or deploys) | Declared side effects, idempotency keys, approval before execution, compensation |

The last row matters most. Business and workflow automation act on outside systems, and a retry that is safe
for a test run may send a second payment or email. No domain module with external effects should be enabled
before declared side effects, idempotency and approval are in place.

### Verifiability by domain

| Domain | What can be checked deterministically | What needs judgement |
|---|---|---|
| Software | Tests, builds, static checks, scope | Design quality, requirement coverage |
| Workflow automation | Schema conformance, dry-run diffs, reconciliation totals | Whether the process is the intended one |
| Research | Citations resolve, quotations match sources | Completeness, correctness of conclusions |
| Data analysis | Recomputation, data-quality rules, fixed query results | Method choice, interpretation |
| Document processing | Field extraction against labelled samples | Ambiguous or damaged inputs |

A judged result must be labelled as judged, with who or what judged it. It must not be reported as a
deterministic pass.

## Dynamic Agent Factory

**Conceptual.** Given a PRD or assignment, the platform would compose a task-specific environment (a
"mini-harness") and submit it for owner review. The environment would state:

| Field | Meaning |
|---|---|
| Role | Planner, implementer, reviewer, researcher and so on |
| Model and provider | Chosen from those the owner has configured |
| Reasoning level | Where the provider exposes one |
| Tools and skills | From the registry; nothing outside it |
| Documentation and context | Pinned sources with provenance |
| Execution environment | Worktree, container or VM |
| Permissions and restrictions | Least privilege; external effects listed |
| Resource and usage budgets | Time, attempts, and tokens or cost where observable |
| Dependencies | Upstream tasks and artifacts |
| Verification requirements | Verifiers and thresholds, fixed before work starts |
| Completion and handoff criteria | What "done" and "blocked" mean |

Two different things must not be confused:

| | Configuring existing agents | Generating standalone harnesses |
|---|---|---|
| Output | A declarative task environment consumed by the existing core and adapters | New program code that runs agents itself |
| Who enforces limits | The universal core | The generated program |
| Review burden | Review data against a schema | Review and test new code |
| Position | **Proposed first step** | Only if a use case cannot be expressed as configuration; generated code would be an ordinary deliverable, verified and approved like any other |

Specialized agents would not talk their way to agreement. They would exchange typed artifacts and handoffs
through the core, each within its own scope and budget, with a verifier that did not produce the work. The
core alone changes task state. An agent cannot widen its own permissions, spawn unbudgeted agents or accept
its own result.

## Security, reliability and sovereign operation

| Principle | V2.0 position |
|---|---|
| Local-first operation | Yes: no server required |
| Provider independence | Adapter boundary exists; real providers unverified |
| Optional external integrations | No mandatory service |
| Owner-controlled credentials and data | Owner key stays with the owner; agent environments are reduced |
| Capability-scoped permissions | Partial: command manifest and per-command authorization |
| Hardened agent isolation | **Not implemented**; mandatory V2.1 |
| Human approval for sensitive operations | Signed approvals |
| Durable execution state | SQLite with backup and reconciliation |
| Independent verification | Fresh exact-commit checkout |
| Reproducible evidence | Hashed run records and logs |
| Safe failure and recovery | Uncertainty widens; unconfirmed processes keep their claim |
| No mandatory paid infrastructure | Yes |

Restrictions that carry forward unchanged:

- [V2.0 release restrictions](../RELEASE_V2_0_RESTRICTIONS.md).
- **Hardened isolation is mandatory before unrestricted or unattended execution.**
- Windows and Linux are mandatory V2.0 platforms. macOS support and mandatory verification are deferred to
  V2.1 under owner decision D.03.

External integration surfaces (MCP, ACP, REST, SDK, Thunderbolt) are covered in
[INTEGRATIONS.md](INTEGRATIONS.md).
