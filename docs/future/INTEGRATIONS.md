# Integration and engine proposals

**Status: none of this is implemented.** Master Harness V2.0 has no Context7, Rust, Otari, MCP, ACP, REST or
SDK integration. External product facts below come from their published documentation as of 2026-12-30;
none were live-tested.

## Context7: documentation grounding and verification

Study: [documentation grounding engine](https://github.com/jenozu/master-harness-v2/tree/a418136539b29dff96b402fe4be0c8a913a4d41e/docs/research/documentation-grounding-engine),
[draft PR #7](https://github.com/jenozu/master-harness-v2/pull/7). Published as a feasibility study; no
prototype, live request or measurement. Its decision: conditionally feasible after V2.0, offline-first,
advisory, with optional REST acquisition.

| Topic | Proposal |
|---|---|
| Interfaces | REST preferred for a pilot (narrow request shape, no new runtime). MCP useful for interactive discovery. CLI for diagnostics; it needs Node |
| Centralized vs agent-level MCP | **Centralized** broker: one query policy, shared cache, audit trail, no agent-held credentials, same behaviour for every provider. Agent-level MCP is quicker to adopt but duplicates queries, leaks more and is hard to audit |
| Versions | Resolve library and version from lockfiles, not agent guesses. An unknown version cannot support an exact-version claim |
| Delivery | Bounded, per-task snippets in the context packet, each with a snapshot reference |
| Provenance | Immutable snapshots with source URLs, digests, versions and retrieval time |
| Cache and offline | Content-addressed local snapshots; offline mode makes no network call and reports `UNAVAILABLE` |
| API correctness | An independent step compares agent claims with snapshots and runs local tests. Retrieval success is not verification |
| Expected benefit | Fewer library hallucinations and repeated searches. **A hypothesis**, to be measured |

**Security and privacy.** Retrieved text is untrusted input: it cannot issue commands, approve anything or
change scope. Send only approved public package names, versions and templated topics; never code, paths,
logs, credentials or private package names. The vendor's data handling, retention and licensing need owner
review before real use.

**Cost.** Context7's [pricing documentation](https://context7.com/docs/plans-pricing) lists a free tier of
1,000 API calls a month with an API key, and paid plans. Terms change. No paid usage without owner approval.

**Acceptance objectives:** the study's gates G1–G8 in its
[benchmark plan](https://github.com/jenozu/master-harness-v2/blob/a418136539b29dff96b402fe4be0c8a913a4d41e/docs/research/documentation-grounding-engine/BENCHMARKS.md)
(proposed thresholds, not measured), including zero outbound secret canaries and unchanged release outcomes
when disabled.

## Rust: native execution and verification

Study: [Rust native engine](https://github.com/jenozu/master-harness-v2/tree/ae9438880fa68786d59865c0ce6607d82b5c7554/docs/research/rust-native-engine),
[draft PR #6](https://github.com/jenozu/master-harness-v2/pull/6). Published as a feasibility study with
Python baselines. **No Rust was written and no Rust speed-up has been measured.**

| Candidate use | Study's position |
|---|---|
| Independent evidence auditor | First candidate: standalone, read-only, advisory |
| Native task execution and process supervision | Second: valuable for quality and containment on Windows and Linux |
| Hashing, fingerprinting, dependency graphs, incremental relevance | Improve the Python algorithms first; port only if profiling still justifies it |
| Concurrent resource management, large event and evidence processing | Scheduling policy and the database writer stay in Python |

| Integration form | Position |
|---|---|
| Standalone executable with a versioned protocol | Preferred: separate failure domain, independent implementation |
| PyO3 native module | Only if inter-process overhead dominates a measured pure-compute hotspot |
| Selective module replacement | Only behind differential tests against the Python reference |
| Full Python rewrite | Rejected without compelling measured evidence |

Measured Python baselines from the study (Linux, three repetitions, synthetic, exploratory): overlap
detection took 2.233 s median at 1,000 independent tasks, and relevance checks 8.987 s median for 10,000
paths across six commands. These describe Python, not what Rust would achieve, and the sizes are not claimed
to be typical.

**Conditions:** representative profiling first; parity on agreed fixtures; identical evidence semantics and
no false reuse; Linux and Windows builds; reproducible artifacts; an owner exception for any toolchain or
dependency; no silent fallback to a weaker mode. A process helper alone is not a sandbox. The study proposes
at least 20% p95 improvement on a targeted fixture and 10% end to end on a representative one, unless the
owner approves a documented quality-only case (see its
[acceptance criteria](https://github.com/jenozu/master-harness-v2/blob/ae9438880fa68786d59865c0ce6607d82b5c7554/docs/research/rust-native-engine/ACCEPTANCE_AND_ROADMAP.md)).

## Otari: optional model gateway

[Otari](https://github.com/mozilla-ai/otari) is Mozilla.ai's Apache-2.0 gateway. No repository study
branch exists for it; this is a documentation review.

| Area | What the project documents | Question for Master Harness |
|---|---|---|
| Model access and routing | OpenAI- and Anthropic-compatible endpoints over many providers | Which adapters, if any, speak to it? |
| API keys | Revocable virtual keys scoped by user, workspace and model | Can provider keys stay outside agent environments? |
| Usage and cost | Usage records and dashboard; pricing must be configured | Can records be matched to task and attempt IDs? |
| Budgets | Checked before dispatch, recorded after | Does a refusal surface as a resumable blocked state? |
| Routing, fallback, failure | Failover, conditional routing, traffic splitting | A silent model change would invalidate a benchmark and must be recorded |
| Traces and observability | Described in [Mozilla.ai's announcement](https://blog.mozilla.ai/otari-own-your-ai-stack/) | What content is stored, and where? |
| Guardrails | Optional inference guardrails | Extra defence only; never a replacement for authorization or verification |
| Analytics | Usage data | Feeds [benchmark](BENCHMARK_SUITE.md) records as provider-reported values |

**Boundaries**

- **Direct Claude Code and Codex execution stays.** The gateway is an optional path beside it.
- Do **not** assume existing subscriptions can be routed through Otari. This is unverified.
- Open-source gateway software does **not** provide free inference: you pay a provider or run your own
  model. The hosted service is a separate, billed offering.
- **No paid API may be activated without explicit owner approval.**
- Scheduling, authorization and verification stay in Master Harness.

**Acceptance objectives (proposed):** budget refusal and provider failure end in a clear, recoverable task
state; every fallback is recorded with the model actually used; secrets appear in no log or export; disabled,
behaviour is identical to V2.0; works with a local model and no paid account.

## Protocols, SDK and external clients

**Conceptual.** All surfaces would call the same core and obey the same authorization.

| Surface | Intended use | First safe scope |
|---|---|---|
| MCP | Agents and clients query status, packets and submit handoffs | Read-only status |
| ACP (Agent Client Protocol) | Drive ACP-compatible agents as one more adapter; or let a client drive the harness | Adapter prototype with a mock agent |
| REST API | Remote or multi-user control | Local loopback, read-only |
| SDK | Embed orchestration in an application | Stable schemas for plan, handoff and export |

[Thunderbolt](https://github.com/thunderbird/thunderbolt), MZLA's open-source AI client, was announced with MCP
and ACP support at differing maturity, so it is a possible external front end. No compatibility has been tested.

**No external surface may carry owner approval** until it can authenticate the owner as strongly as the
current terminal passphrase flow. Network exposure also depends on V2.1 isolation.

## Haystack

See [HAYSTACK_EVALUATION.md](HAYSTACK_EVALUATION.md).
