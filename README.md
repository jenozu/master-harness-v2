# Master Harness V2

**Define the objective. Orchestrate the intelligence. Verify the outcome.**

Master Harness coordinates AI coding agents and deterministic local execution across a software project.
AI reasons. Ordinary code schedules, claims, runs checks, records evidence and decides what counts as done.

> **Status: V2.0 release candidate, not accepted.** V2.0 is a
> [restricted release](docs/RELEASE_V2_0_RESTRICTIONS.md) for trusted, cooperative agents on controlled,
> low-risk projects. Real-provider and Windows desktop acceptance have not been run. Only the owner grants
> acceptance ([draft PR #1](https://github.com/jenozu/master-harness-v2/pull/1)).

**Today** it orchestrates work on Git repositories. **The long-term aim** is a general-purpose,
provider-agnostic, requirements-driven AI orchestration platform. That aim is direction, not a shipped
feature: see [Where it is going](#where-it-is-going).

## The problems it addresses

| Problem with unmanaged agent sessions | What Master Harness does |
|---|---|
| An agent reports success that nobody checked | Runs the checks itself, in a fresh checkout of the exact commit. Claimed test results are recorded and never trusted |
| Two agents change the same files | Transactional claims, file-scope locks and one Git worktree per task |
| Context is lost when a session or usage limit ends | Task state, handoffs and the worktree persist, so another session or provider can continue |
| Every change re-runs every check | Reuses earlier evidence only when the inputs it depends on are unchanged |
| An agent edits its own tests or permissions | The owner signs commands, policy and plan; protected changes need a signed approval |
| A crash leaves the state unclear | SQLite state, recovery and reconciliation; unfinished runs are never counted as passes |

## How it works

```mermaid
flowchart LR
  O[Owner] -->|signs plan, commands, policy| S[(state.db)]
  O -->|approvals| S
  S --> SCH[Scheduler]
  SCH -->|SCRIPT tasks| X[Deterministic executor]
  SCH -->|AGENT tasks: packet and worktree| A[Agent adapter<br/>manual, mock or CLI process]
  A -->|structured handoff| SCH
  X --> E[Evidence: logs, hashes, exact commit]
  E --> V{Verification and<br/>acceptance gates}
  V -->|pass| ACC[Accepted]
  V -->|fail or unknown| BLK[Retry or blocked]
```

Planning can be done by a person or an AI session. Master Harness validates the resulting task graph; it
does not decompose a requirements document by itself.

## Current capabilities

Three levels of evidence are used below:

- **Implemented**: in the code, with automated tests.
- **Reviewed**: also checked by an independent QA pass, at the commit and scope given in
  [Verification evidence](#verification-evidence).
- **Awaiting acceptance**: not yet run against real providers or a real desktop.

| Capability | Level | Notes and limits |
|---|---|---|
| Provider-independent orchestration (manual, mock, process adapters) | Implemented; **real providers awaiting acceptance** | The process adapter has only been run with fake CLIs |
| Task graph, typed dependencies, automatic scheduling | Reviewed | One scheduler per project |
| Persistent project and execution state (SQLite, WAL) | Implemented | One machine; no network drives |
| Cross-provider continuation from persisted state | Implemented; **awaiting acceptance** | Tested with two mock providers, not two real models |
| Independent verification and acceptance gates | Reviewed | Optional second-agent review never replaces deterministic checks |
| Dependency-aware incremental verification | Reviewed | Needs a declared component map; an omitted dependency cannot be detected |
| Evidence reuse and invalidation | Reviewed | Unknown impact widens to the whole tree |
| Resource locking and concurrency | Reviewed | File scope is enforced at handoff, not while an agent writes |
| Bounded retries, failure recovery, stale-claim handling | Implemented; scheduler cancellation reviewed | Windows descendant-process cleanup is best effort |
| Owner authorization with Ed25519 signatures | Reviewed (integration, not cryptanalysis) | Protects against an agent without your passphrase, not a hostile same-user process |
| Traceability and durable evidence | Implemented | Tasks carry `sources` and `acceptance` fields; there is no automated requirement-coverage report |
| Release gate on required hosted checks at the exact SHA | Reviewed | The harness reads results; it never pushes or merges |
| Local-first execution | Implemented | No server or API key required |

## Verification evidence

### Hosted CI
[Run 52625906133](https://github.com/jenozu/master-harness-v2/actions/runs/52625906133) passed at
`ce4741de93964818259e74bcf9514fa051587041` on Linux (Python 3.10 and 3.12) and Windows (Python 3.12).

### Independent QA

| Workstream | Result | Commit reviewed |
|---|---|---|
| [QA.01 security corrections](https://github.com/jenozu/master-harness-v2/blob/dd728332b8011679ddc755b28bdef5ded5675e1b/docs/reassessment/QA.01/ROUND-02/REPORT.md) | PASS for restricted scope; isolation deferred | `46401cf` |
| [QA.02 incremental verification](https://github.com/jenozu/master-harness-v2/blob/025d059404e3027cb3043375100224dca0032cd4/docs/reassessment/QA.02/ROUND-03/REPORT.md) | PASS for the two residual findings | `06679b7` |
| [QA.03 orchestration](https://github.com/jenozu/master-harness-v2/blob/8b90ea97a2aee9a1ab9eed0036b4dd207c50aac3/docs/reassessment/QA.03/ROUND-02/REPORT.md) | PASS for restricted scope | `46401cf` |
| [QA.04 integration review](https://github.com/jenozu/master-harness-v2/blob/37552595640558d64c8c6464d3e944ba0a90502c/docs/reassessment/QA.04/REPORT.md) | CONDITIONAL; final acceptance blocked | `06679b7` |

These are scoped results at earlier commits, not acceptance of the release SHA. `executor.py` and
`incremental.py` changed between `46401cf` and `06679b7`; `harness/` did not change between `06679b7` and
`ce4741d`.

### Measured: incremental verification (synthetic)

Measured independently by QA.02 at `06679b7`: six components, six successive one-component changes,
checks that only sleep.

| Scenario | Checks selected | Executed | Reused | Verification-call time |
|---|---:|---:|---:|---:|
| Complete component map | 36 | 11 | 25 | 7.22 s |
| No component map | 36 | 36 | 0 | 19.26 s |

This shows that reuse works for a deliberately isolated fixture. It is **not** a measurement of project-wide
time, token or cost savings. Times exclude checkout preparation and wider orchestration, and vary by machine.

### Measured: V1 compared with V2 (single samples)

From [docs/COMPARISON.md](docs/COMPARISON.md): ten trivial checks on Windows 11, one run each, at an earlier
commit. With all checks passing, V2 was **slower** (2.31 s against 1.53 s) because it builds a worktree and
records hashed evidence. When the second check failed, V2 still completed the other 9 of 10; V1 completed 1.

No token or money savings are measured or claimed.

## Requirements and installation

Python 3.10+, Git, and one Python package, `cryptography` (installed with the harness). No API keys, no
server, no administrator rights for the harness itself. **Supported: Windows and Linux.** macOS is not
verified and is deferred to V2.1.

Until V2.0 is merged, clone the `build/v2` branch.

**Windows (Command Prompt).** Full first-time steps: [docs/WINDOWS_SETUP.md](docs/WINDOWS_SETUP.md).

```bat
git clone --branch build/v2 https://github.com/jenozu/master-harness-v2.git
cd master-harness-v2
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -e .
harness.bat --help
```

**Linux.**

```sh
git clone --branch build/v2 https://github.com/jenozu/master-harness-v2.git
cd master-harness-v2
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
sh harness.sh --help
```

## Quick start

Replace `PROJECT` with a Git repository that has at least one commit. On Linux use `sh harness.sh` in place
of `harness.bat`.

```bat
harness.bat owner init
harness.bat init -C PROJECT
harness.bat discover --write -C PROJECT
rem Copy approved commands into .harness\commands.json and write .harness\plan.json
harness.bat validate -C PROJECT
harness.bat trust -C PROJECT
harness.bat start -C PROJECT
harness.bat status -C PROJECT
```

`owner init` is once per machine. `trust` shows what will be allowed to run and asks for your passphrase.
Run both in your own terminal, never inside an agent session. After a restart or crash:
`harness.bat resume -C PROJECT`.

To see the flow without real agents (mock providers, disposable repository):

```sh
python examples/demo/run_demo.py
```

## Practical uses

**Within V2.0's scope** (low-risk repositories, attended or periodically reviewed):

- Split a feature across agent sessions with non-overlapping file scopes and an integration check.
- Hand a half-finished task from one coding tool to another without repeating the context.
- Run a project's deterministic checks as gated tasks and keep hashed evidence of each result.
- Require owner sign-off before changes to CI, harness configuration or other protected paths.

**Not yet supported:** business process automation, research, data analysis, document processing and other
non-software domains.

## Security and operating restrictions

- Agents and their commands run as **your OS user**. Master Harness is not a sandbox or a security boundary.
- Do not run untrusted agents or code, and do not use projects with production credentials, deployment
  rights or customer data.
- No unattended operation on projects that hold secrets, production access or irreversible operations.
- Hardened controller/worker isolation is **mandatory before unrestricted or unattended operation** (V2.1).
- Enforce branch protection on your remotes. The harness never pushes or merges.
- `network: false` is enforced only on Linux hosts that allow unprivileged namespaces.

Details: [release restrictions](docs/RELEASE_V2_0_RESTRICTIONS.md) · [security model](docs/SECURITY_MODEL.md)

## Current limitations

- Claude Code and Codex have not been run through the harness.
- The double-click and PowerShell launchers have not been re-run by hand since remediation.
- Verification is command exit codes; there is no built-in judging of non-code deliverables.
- No automatic conflict resolution, parallel schedulers or cross-machine coordination.
- No token or cost measurement.

Full list: [docs/LIMITATIONS.md](docs/LIMITATIONS.md)

## Where it is going

The confirmed direction is a platform that takes a clear PRD, statement of work or structured objective and
coordinates the agents, tools, workflows and verification needed to deliver it: software, AI applications,
business and workflow automation, research, data analysis, document processing, specialized agents and
further domains through extensions. The guiding rule is **deterministic software wherever possible, AI
wherever necessary**. A missing capability, permission, clear requirement or means of verification must
block the work, not produce a claim of completion. A PRD never grants permissions.

```mermaid
flowchart TB
  subgraph now[Current V2.0: software repositories]
    CORE[Scheduling, state, claims, locks]
    VER[Verification and evidence]
    AUTH[Owner authorization]
    ADP[Agent adapters]
  end
  subgraph next[Proposed: at most a narrow form exists today]
    REQ[Requirements interpretation] --> PLAN[Planning and decomposition]
    PLAN --> COMP[Agent and harness composition]
    REG[Component and capability registry]
    DOM[Domain modules]
    KNOW[Knowledge and context]
    PERF[Analytics and benchmarks]
    OUT[Deliverables and reporting]
  end
  COMP -.-> CORE
  REG -.-> CORE
  DOM -.-> VER
  KNOW -.-> ADP
  CORE -.-> PERF
  VER -.-> OUT
```

| Stage | Contents | Standing |
|---|---|---|
| V2.0 acceptance | Desktop and real-provider trial, owner acceptance | Approved, in progress |
| V2.1 | Hardened isolation, macOS, non-blocking external waits | Approved commitments |
| Research | Context7 grounding, Rust engine, Otari gateway, Haystack-inspired pipelines, benchmark suite | Candidates; no version assigned |
| Platform | Domain-independent core, agent factory, general runtime, RAG, SDK and protocols, PRD-driven execution | Confirmed vision; conceptual, no version assigned |
| Methodology | [Adaptive Development Methodology Engine](docs/FUTURE_IMPLEMENTATIONS.md#fi-14-adaptive-development-methodology-engine) | Proposed research and development; no version assigned |

All of these remain proposals. The current priority is V2.0 Windows desktop acceptance, real-provider testing
and final release verification.

### Proposed: process proportional to risk

The **Adaptive Development Methodology Engine** would keep Master Harness from adding needless administration:
**maximum useful output with minimum necessary process, without compromising correctness, security or
reliability.** It is not implemented.

- Lightweight, standard, high-assurance and infrastructure-critical execution profiles, chosen by risk per
  component rather than applying maximum rigor to a whole project.
- Early working prototypes, then bounded vertical slices, with automatic progression between authorized
  assignments.
- Targeted verification and evidence reuse; critical defects fixed at once, lesser ones batched.
- Minimal, automatically maintained documentation, and escalation only for material blockers, security
  concerns or out-of-scope decisions.
- Reviews and release checks consolidated and sized to risk, with overhead, retries, redundant verification
  and owner interventions measured.

## Documentation

**Using V2.0:** [Getting started](docs/GETTING_STARTED.md) · [Windows](docs/WINDOWS_SETUP.md) ·
[Configuration](docs/PROJECT_CONFIGURATION.md) · [Tasks](docs/TASK_SCHEMA.md) ·
[Agents](docs/AGENT_PROTOCOL.md) · [Handoffs](docs/HANDOFF_PROTOCOL.md) ·
[Adapters](docs/PROVIDER_ADAPTERS.md) · [Local execution](docs/LOCAL_EXECUTION.md) ·
[Concurrency](docs/CONCURRENCY_AND_LOCKING.md) · [Approvals](docs/APPROVAL_POLICY.md) ·
[Recovery](docs/RECOVERY.md) · [CI](docs/CI_OPTIMIZATION.md) ·
[Migration from V1](docs/MIGRATION_FROM_MASTER_HARNESS.md)

**Design and assurance:** [Architecture](ARCHITECTURE.md) · [Specification](master-harness-v2.md) ·
[Release roadmap](ROADMAP.md) · [Security](docs/SECURITY_MODEL.md) · [Limitations](docs/LIMITATIONS.md) ·
[Acceptance tests](docs/ACCEPTANCE_TESTS.md) · [Remediation record](docs/remediation/README.md)

**Future work (proposals):** [Roadmap and register](docs/FUTURE_IMPLEMENTATIONS.md) ·
[Platform architecture](docs/future/PLATFORM_ARCHITECTURE.md) ·
[Haystack evaluation](docs/future/HAYSTACK_EVALUATION.md) ·
[Context7, Rust, Otari and protocols](docs/future/INTEGRATIONS.md) ·
[Benchmark suite](docs/future/BENCHMARK_SUITE.md) ·
[Documentation handoff](docs/future/DOCUMENTATION_HANDOFF.md)

## Contributing and license

Read [AGENTS.md](AGENTS.md) before changing code: standard library only apart from `cryptography`, and any
behaviour claimed in documentation needs a test.

**No license file has been added yet.** The repository is publicly readable, but no open-source license
grants permission to reuse or redistribute it. Ask the owner before doing either.
