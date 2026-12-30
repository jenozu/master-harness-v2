# Master Harness: future implementations and roadmap

Owner-confirmed vision (2026-12-30): Master Harness should be a general-purpose, provider-agnostic,
requirements-driven orchestration platform. Given a clear PRD or statement of work, it should compose
appropriate agents and deterministic workflows, execute authorized work, verify outcomes and deliver
evidence-backed results across software, AI applications, workflow automation, research, data analysis and
other supported domains. A PRD alone does not grant permissions or supply missing capabilities.

**Define the objective. Orchestrate the intelligence. Verify the outcome.**

## Release boundary

Finish restricted V2.0 acceptance unchanged. This document authorizes no implementation, paid service,
production access, merge or release-gate waiver. V2.1 hardened isolation remains mandatory before
unrestricted or unattended operation; macOS support and verification are deferred to V2.1 per D.03. Preserve
offline and local operation, existing CLI subscription workflows, owner approval and dependency restrictions
unless separately approved.

Owner direction (2026-12-30): every future initiative, FI-01 to FI-14, remains a documented proposal. The
immediate priority is V2.0 Windows desktop acceptance, real-provider execution testing and final release
verification. Future development planning resumes after V2.0 is finalized and tested in practice.

## Standing of each item

| Label | Meaning |
|---|---|
| **Approved** | Owner-approved commitment, recorded in the repository |
| **Candidate** | Research candidate; may be adopted, deferred or rejected |
| **Conceptual** | Part of the confirmed direction, without a design approved for implementation |

Only Approved items have a release version.

## Approved commitments

| ID | Item | Version | Prerequisites | Measurable acceptance |
|---|---|---|---|---|
| R-01 | Restricted release acceptance | V2.0 | Hosted `required` green at the final SHA (observed for `ce4741d`); Windows desktop and real-provider trial; owner acceptance | The pass criteria in [WINDOWS_ACCEPTANCE](remediation/release-preparation/WINDOWS_ACCEPTANCE.md) and explicit owner acceptance |
| R-02 | Hardened controller/worker isolation | V2.1 (mandatory before unrestricted or unattended use) | Owner-approved threat model | Steps V2.1-1 to V2.1-7 in [release restrictions](RELEASE_V2_0_RESTRICTIONS.md) |
| R-03 | macOS support and mandatory verification | V2.1 | D.03 | Full suite passes on macOS in the required gate at an exact SHA |
| R-04 | Non-blocking external waits and deterministic CI monitoring | V2.1 | Resumable wait state | As in [ROADMAP](../ROADMAP.md): wait recorded with exact SHA and run ID, bounded checks, control returned, resume on result |

## Future work register

| ID | Initiative | Standing | Depends on | Measurable acceptance objective (proposed) | Detail |
|---|---|---|---|---|---|
| FI-01 | Domain-independent core | Conceptual; study first | R-01 | Software, synthetic business-automation and research workflows run on one unchanged core with domain verifiers; V2.0 tests still pass | [Architecture](future/PLATFORM_ARCHITECTURE.md) |
| FI-02 | PRD planning and agent factory | Conceptual | FI-01, FI-09, FI-08 | For a fixed PRD set, every requirement maps to a task and a verifier or is reported as blocked; no task receives an unapproved tool | [Factory](future/PLATFORM_ARCHITECTURE.md#dynamic-agent-factory) |
| FI-03 | General agent runtime and integrations | Candidate | FI-01, FI-08 | One direct-inference or local-model adapter completes a fixture with the same gates as a CLI agent | [Integrations](future/INTEGRATIONS.md) |
| FI-04 | Otari gateway feasibility | Candidate | FI-07 telemetry | Budget refusal, fallback, redaction and offline cases behave as specified; disabled behaviour unchanged | [Otari](future/INTEGRATIONS.md#otari-optional-model-gateway) |
| FI-05 | Context7 documentation grounding | Candidate; study published ([PR #7](https://github.com/jenozu/master-harness-v2/pull/7)) | R-01, owner privacy and cost decisions | Study gates G1–G8 | [Context7](future/INTEGRATIONS.md#context7-documentation-grounding-and-verification) |
| FI-06 | Rust native engine | Candidate; study published ([PR #6](https://github.com/jenozu/master-harness-v2/pull/6)) | R-01, Python baseline and optimization | Parity, zero false reuse, and measured improvement as in the study's criteria | [Rust](future/INTEGRATIONS.md#rust-native-execution-and-verification) |
| FI-07 | Performance analytics and benchmark suite | Candidate | R-01 | Third party reproduces synthetic results; seeded defects are detected | [Benchmarks](future/BENCHMARK_SUITE.md) |
| FI-08 | Security and reliability | Approved parts are R-02 to R-04; the rest Candidate | R-01 | Capability-scoped permissions, approval for external side effects, safe retries and idempotency, evidence-backed gates, each with an adversarial test | [Security](future/PLATFORM_ARCHITECTURE.md#security-reliability-and-sovereign-operation) |
| FI-09 | Haystack-inspired components and pipelines | Candidate | FI-01 | Invalid connections rejected before execution; changes invalidate trust; no new mandatory dependency | [Haystack](future/HAYSTACK_EVALUATION.md) |
| FI-10 | Knowledge retrieval and RAG | Conceptual | FI-09 | Retrieval recall and citation precision thresholds met on a labelled corpus; offline mode makes no network call | [Haystack](future/HAYSTACK_EVALUATION.md) |
| FI-11 | External tool and workflow integrations (for example n8n) | Conceptual | FI-01, FI-08 | No external effect without approval; a replayed task causes no duplicate effect | [Architecture](future/PLATFORM_ARCHITECTURE.md) |
| FI-12 | Application SDK and open protocols (MCP, ACP, REST) | Conceptual | FI-08; R-02 for network exposure | Versioned schemas; unauthenticated callers cannot approve or change state | [Protocols](future/INTEGRATIONS.md#protocols-sdk-and-external-clients) |
| FI-13 | General-purpose PRD-driven execution | Conceptual; the end goal | FI-01, FI-02, FI-07, R-02 | On a held-out set of PRDs across at least three domains, outcomes are verified or explicitly blocked, with zero false completions | [Architecture](future/PLATFORM_ARCHITECTURE.md) |
| FI-14 | Adaptive Development Methodology Engine | Conceptual; research and development | R-01, FI-07 | On paired fixtures, less process overhead than a fixed maximum-rigor baseline, with no more escaped defects and no control bypassed | [Methodology](#fi-14-adaptive-development-methodology-engine) |

Acceptance objectives and study thresholds are targets to agree, not results.

## Initiative scope

Scope and acceptance direction for FI-01 to FI-08, carried over from the first version of this register
([PR #8](https://github.com/jenozu/master-harness-v2/pull/8)). Research status is updated.

### FI-01: Domain-independent core

Separate Git/software-specific assumptions from scheduling, state, resources, evidence, recovery and permissions. Demonstrate software, synthetic business automation and research workflows using the same core with domain-specific verifiers.

### FI-02: PRD planning and agent factory

Convert requirements into traceable tasks, dependencies, capability requirements, scoped tools/skills and acceptance criteria. Owner reviews plan and risk; missing capabilities block rather than fabricate success. Generate task-specific contexts, not necessarily standalone harness programs.

### FI-03: General agent runtime and integrations

Evaluate direct inference, local models, application SDK, MCP/ACP/REST, Haystack and workflow engines such as n8n. Prefer reuse over rebuilding. Support both building AI-powered apps and operating their agents where appropriate.

### FI-04: Otari gateway feasibility

Evaluate optional provider-neutral gateway adapter for API-compatible inference, routing, budgets, key management, traces and usage metrics. Keep project-level scheduling, authorization and verification in Master Harness. Compare direct CLI, direct API and gateway paths; never assume Claude Code/Codex subscription compatibility or free inference. Test budget refusal, routing/failure semantics, privacy, redaction, local/offline fallback and trace correlation. No paid API without explicit approval.

### FI-05: Context7 documentation grounding

Evaluate MCP, REST and CLI, agent-level versus centralized provider-independent documentation grounding and verification engine. Pin library/version and provenance; treat retrieved text as untrusted; minimize outbound data; support offline cached documentation and fail-safe fallback. Benchmark factual/API correctness, retrieval latency, token usage where available and reproducibility. Prior research location: docs/research/documentation-grounding-engine/ (branch research/documentation-grounding-engine; published as draft PR #7).

### FI-06: Rust native engine

Evaluate standalone Rust executable versus PyO3 versus rewrite; prioritize measured bottlenecks, independent evidence auditor and native execution engine. Preserve Python reference semantics, cross-platform operation, evidence integrity, dependency policy and fallback. Benchmark representative workloads, startup, CPU/memory and end-to-end time; require parity and measured benefit before adoption. Prior research location: docs/research/rust-native-engine/ (branch research/rust-native-engine; published as draft PR #6).

### FI-07: Performance analytics and benchmark suite

Integrate Agent Profiler research where useful. Measure wall time, active/idle time, checks executed/reused, quality, interventions, recovery and provider usage when observable. Compare no harness, V1 and V2 on identical fixtures, pinned model/settings and independent acceptance criteria; repeat trials and report uncertainty. Separate synthetic from real workloads; unknown usage stays unknown. Standardized orchestration, continuity, security, recovery and verification evals; no invented scores.

### FI-08: Security and reliability

Harden controller/worker isolation, Windows process containment, nonblocking external waits and macOS acceptance as already deferred. Require capability-scoped permissions, approval for external side effects, safe retries/idempotency and evidence-backed release gates.

## FI-14: Adaptive Development Methodology Engine

**Status: proposed research and development. Not implemented, and no release version assigned.**

Objective: Master Harness should speed development up, not add administration. It would match development and
execution policy to the risk of the work. Guiding principle: **maximum useful output with minimum necessary
process, without compromising correctness, security or reliability.**

### Proposed execution profiles

The intent of each profile is illustrative; defining them is part of the research.

| Profile | Intended for | Process intent |
|---|---|---|
| Lightweight | Prototypes and low-risk, reversible work | Targeted checks, minimal records |
| Standard | Ordinary product work | Targeted checks plus dependents, one consolidated review |
| High assurance | Authentication, money, personal data and similar components | Broader verification and independent review |
| Infrastructure critical | Deployment, migrations, the harness's own controls | Full verification, explicit owner gates, tested recovery |

### Proposed capabilities

- **Component-level risk assessment:** rigor follows the risk of each component, not the riskiest part of the
  whole project.
- **Working software early:** an end-to-end prototype first, then bounded, coherent vertical slices.
- **Automatic progression** between authorized assignments, without asking the owner to approve what is
  already approved.
- **Targeted verification** with reuse of evidence that is still valid.
- **Defect handling:** critical defects are fixed immediately; lesser ones are collected into refinement
  batches.
- **Minimal documentation and handoffs**, maintained automatically.
- **Escalation only** for material blockers, security concerns or decisions outside the authorized scope.
- **Proportionate assurance:** consolidated independent reviews and release verification sized to project risk.
- **Overhead measurement:** administrative time, unnecessary retries, redundant verification and owner
  interventions.

### Proposed safeguards

- A profile changes how much process runs, never what is permitted. It cannot bypass owner authorization,
  protected-path approvals, required hosted checks or the isolation requirement.
- An agent may raise a component's risk level but not lower it.
- A shared component takes the highest profile among the components that depend on it.
- Batched defects stay recorded and visible at release time.

### What V2.0 already has

Automatic scheduling of ready tasks, verification tiers 1 to 4 ([CI optimization](CI_OPTIMIZATION.md)),
component-aware evidence reuse and local run metrics. It has no risk profiles and does not measure process
overhead.

### Acceptance objectives (targets to agree, not results)

1. A baseline of overhead, retries, redundant checks and owner interventions is measured before any change.
2. On the same fixtures, adaptive profiles lower that overhead and the time to first working end-to-end
   result.
3. Escaped defects, including seeded critical ones, do not increase.
4. Adversarial tests show that no profile bypasses a protected control.

The method in the [benchmark suite](future/BENCHMARK_SUITE.md) applies.

## Dependency graph

Arrows show prerequisites, not dates.

```mermaid
flowchart LR
  R1[R-01 V2.0 acceptance] --> R2[R-02 isolation]
  R1 --> R3[R-03 macOS]
  R1 --> R4[R-04 external waits]
  R1 --> F7[FI-07 benchmarks]
  R1 --> F1[FI-01 domain-independent core]
  R1 --> F5[FI-05 Context7]
  R1 --> F6[FI-06 Rust]
  R1 --> F8[FI-08 security and reliability]
  F7 --> F4[FI-04 Otari]
  F1 --> F9[FI-09 components and pipelines]
  F9 --> F10[FI-10 retrieval and RAG]
  F1 --> F3[FI-03 agent runtime]
  F8 --> F3
  F1 --> F11[FI-11 workflow integrations]
  F8 --> F11
  F8 --> F12[FI-12 SDK and protocols]
  R2 --> F12
  F1 --> F2[FI-02 agent factory]
  F9 --> F2
  F8 --> F2
  F2 --> F13[FI-13 PRD-driven execution]
  F7 --> F13
  R2 --> F13
  F7 --> F14[FI-14 adaptive methodology]
```

## Architectural relationship

Master Harness is the objective and work control plane. Claude Code and Codex are existing agent runtimes.
Otari is a potential model-access gateway for compatible agents. Haystack and other frameworks can supply
specialized execution capabilities. Gateway controls do not replace task authorization or independent output
verification.

The first Otari description came from an event slide supplied by the owner. It has since been compared with
public documentation only ([integrations](future/INTEGRATIONS.md#otari-optional-model-gateway)); integration
capability is not independently verified.

## Proposed sequencing (not approved version commitments)

1. Complete V2.0; preserve the mandatory V2.1 security and platform commitments.
2. Conduct the domain-independence architecture study first, with bounded documentation-grounding, Rust and
   gateway feasibility research in parallel where safe.
3. Establish a telemetry and benchmark baseline before optimizing anything.
4. Prove non-software workflows with synthetic data.
5. Then add planning and composition, and optional runtime integrations.

Require owner approval of each implementation scope and its measurable acceptance criteria. Publish durable
research and evidence on scoped branches and pull requests. Make no changes to the current release candidate.
