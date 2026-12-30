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

Acceptance objectives and study thresholds are targets to agree, not results.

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
```

## Architectural relationship

Master Harness is the objective and work control plane. Claude Code and Codex are existing agent runtimes.
Otari is a potential model-access gateway for compatible agents. Haystack and other frameworks can supply
specialized execution capabilities. Gateway controls do not replace task authorization or independent output
verification.

## Proposed sequencing (not approved version commitments)

1. Complete V2.0; preserve the mandatory V2.1 security and platform commitments.
2. Establish a telemetry and benchmark baseline before optimizing anything.
3. Study domain independence first, with bounded documentation-grounding, Rust and gateway research in
   parallel where safe.
4. Prove non-software workflows with synthetic data.
5. Then add planning and composition, and optional runtime integrations.

Require owner approval of each implementation scope and its measurable acceptance objectives. Publish
research and evidence on scoped branches and pull requests. Make no changes to the current release candidate.
