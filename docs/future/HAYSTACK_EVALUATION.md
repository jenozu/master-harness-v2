# Haystack-inspired architecture: bounded evaluation

**Status: research and proposal.** No Haystack code is used, copied or depended on by Master Harness.
Review date: 2026-12-30. This was a documentation review only: Haystack was not installed, run or
benchmarked, and its source was not audited.

**Objective:** adopt useful architectural practices and build native capabilities where they pay off, so
that Haystack never has to be a mandatory framework. The goal is architectural independence, not feature
parity.

## Sources reviewed

- [Components](https://docs.haystack.deepset.ai/docs/components)
- [Pipelines](https://docs.haystack.deepset.ai/docs/pipelines)
- [Serialization](https://docs.haystack.deepset.ai/docs/serialization)
- [Retrievers](https://docs.haystack.deepset.ai/docs/retrievers)
- [Evaluation](https://docs.haystack.deepset.ai/docs/evaluation) and [evaluators](https://docs.haystack.deepset.ai/docs/evaluators)
- [Haystack 3.0 release notes](https://haystack.deepset.ai/release-notes/3.0.0)
- [Repository](https://github.com/deepset-ai/haystack) (Apache-2.0)

Haystack 3.0 changed its core noticeably (for example, the separate `AsyncPipeline` class was removed), so
pin a version before any integration work and re-check these pages.

## Comparison

**Native**: build in Master Harness. **Reuse**: adopt a design or a small, attributed piece.
**Optional**: call Haystack as an external, opt-in component.

| Practice | What Haystack documents | Master Harness today | Proposed |
|---|---|---|---|
| Modular, reusable components | Components with a `run()` method, composed into pipelines; whole pipelines can be wrapped as one component | Task types and manifest commands | **Native**: a component contract declaring inputs, outputs, side effects, permissions and verifier |
| Typed interfaces and contracts | `connect()` rejects mismatched types, unmatched names and occupied inputs | Typed handoff fields; version contracts between repositories | **Native**: validate contracts before `trust`, using a standard-library schema subset |
| Component registry | Classes resolved by import path, restricted by a module allowlist | Signed command manifest | **Native**: a signed registry of named, versioned components. No import of arbitrary paths from configuration |
| Serializable pipelines | YAML out of the box, with custom marshallers | JSON `plan.json`, hashed and signed | **Native**: JSON pipeline definitions under the same signature. Avoids a YAML dependency |
| Dynamic composition | Pipelines are built in code | Plan is authored, then signed | **Native**: generated pipelines are proposals until validated and signed |
| Routing and branching | Router components; loops with a run cap | `depends_on`, `complexity` routing, bounded retries and continuations | **Native**: deterministic predicates on typed outputs, explicit loop bounds, every branch recorded |
| Async and parallel execution | `run_async` with a concurrency limit | Parallel claims with resource locks | **Native**: extend the scheduler; keep locks and fencing authoritative |
| Agent tool calling | Agent runs tools, with lifecycle hooks and human confirmation | Tools belong to the external agent runtime; harness approves commands | **Native** policy and approval; **Optional** Haystack Agent as one more adapter |
| Retrieval-augmented generation | Retrieval and generation composed as pipelines | None | **Optional** first; native only if measurements justify it |
| Document stores and indexing | Many store integrations tied to matching retrievers | None | **Optional**. Rebuilding stores would be poor value |
| Semantic and hybrid retrieval | BM25, dense and sparse embedding, hybrid merging | None | Native full-text baseline is worth testing; **Optional** for dense and hybrid |
| Ranking and reranking | Ranker components | None | **Optional** |
| Context assembly and management | Retrieval, ranking, filtering, routing and memory under explicit control | Character-budgeted packets with dependency handoffs | **Native**: keep the budget; add provenance and token measurement where observable |
| Model abstraction | Vendor-agnostic generator integrations | Agent-CLI adapters, not model APIs | **Optional** gateway or SDK; see [INTEGRATIONS.md](INTEGRATIONS.md) |
| Streaming execution events | Pipelines can stream chunks | Append-only event log, no streaming API | **Native**: a read-only event stream derived from the log |
| Evaluation and testing | Statistical and model-based evaluators, end to end or per component | Deterministic checks and acceptance gates | **Native** gates; **Reuse** metric definitions; model-judged scores stay advisory |
| Custom component development | Decorated classes with `to_dict`/`from_dict` where needed | Any program as a manifest command | **Native**: a component is a program with a JSON contract, so it can be written in any language |
| Extensible integrations | A large integration ecosystem | Adapter interface | **Native** interface; **Optional** packages behind it |

## Why the three options

| Option | For | Against | Use when |
|---|---|---|---|
| Native | One state, permission and evidence model; no dependency | Build and maintenance cost | The capability is part of the control plane |
| Selective reuse | Proven design without re-inventing | Attribution duties; drift from upstream | A small, stable piece has clear value |
| Optional integration | Mature retrieval and model support at once | Dependency tree, version churn, separate security review | The capability is mature elsewhere and not core |

**Recommendation (not yet approved):** native for contracts, registry, pipeline definition, routing,
execution events and gates; optional integration for retrieval, stores, ranking and RAG. Prefer a native
replacement only after it shows a measured advantage, better consistency or less dependency complexity.

## Fitting it into the existing architecture

- **Deterministic orchestration:** the scheduler runs the pipeline graph. A component never schedules work.
- **Persistent state:** each component execution is a task or run with the same recovery rules.
- **Authorization:** the signature covers the pipeline, component versions and permissions. Changing any of
  them needs `trust` again.
- **Evidence:** each component records input and output digests. Reuse follows the existing rule: identical
  relevant inputs only; unknown means run again. A model call is not reproducible, so its output is
  evidence of what happened, not a cacheable "pass".
- **Untrusted content:** retrieved documents are data. They cannot add components, change routes or grant
  permissions.
- **Isolation:** an optional Haystack component runs as a separate process in its own environment, so the
  core keeps its standard-library rule.

## Dependency, privacy and licensing conditions

- Any integration needs an explicit owner exception to the standard-library policy in
  [AGENTS.md](../../AGENTS.md).
- Haystack reports anonymous usage statistics by default, with an opt-out. An integration must disable it to
  stay local-first.
- Haystack's deserialization allowlist can be bypassed with `unsafe=True`. Never load untrusted pipeline
  files that way.
- Haystack is licensed under Apache-2.0. Adopting an idea copies no code. If code is ever copied or
  distributed, keep the license and notices, mark modifications, and record the source version.

## Proposed acceptance objectives

1. Invalid type, name or permission connections are rejected before execution in every seeded fixture.
2. A serialized pipeline round-trips to an identical digest.
3. Any change to a pipeline, component version or permission invalidates trust.
4. With pipelines unused, existing V2.0 tests pass unchanged and no dependency is added.
5. A replacement of an optional integration by native code is accepted only with a paired measurement on
   fixed fixtures showing no loss of quality.
