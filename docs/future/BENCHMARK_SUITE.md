# Master Harness Benchmark Suite (proposal)

**Status: proposed. The suite does not exist and there are no suite scores.** It would evaluate
*orchestration systems*, not language models, and present results in the clear, versioned way model
benchmarks do.

## Existing measurements

| Measurement | Kind | What it supports | What it does not |
|---|---|---|---|
| [`benchmarks/incremental.py`](../../benchmarks/incremental.py) | Synthetic | With a complete map, 11 of 36 selected checks ran; without one, all 36 ran ([QA.02](https://github.com/jenozu/master-harness-v2/blob/025d059404e3027cb3043375100224dca0032cd4/docs/reassessment/QA.02/ROUND-03/REPORT.md)) | Project-wide time, token or cost savings |
| [`benchmarks/compare.py`](../../benchmarks/compare.py), [results](../COMPARISON.md) | Synthetic, one sample | V1 and V2 behave differently on failure; V2 costs more per trivial check | Any stable timing ratio |
| [Rust study baselines](https://github.com/jenozu/master-harness-v2/blob/ae9438880fa68786d59865c0ce6607d82b5c7554/docs/research/rust-native-engine/BENCHMARKS.md) | Synthetic, three repetitions | Candidate Python hotspots | Rust performance |
| `harness metrics` | Real runs, local counts | Assignments, commands, failures, recoveries, reuse, wall time | Quality, tokens, cost |

**No real-project measurement exists yet.**

## Categories

| Category | Example primary metric | Example fixture |
|---|---|---|
| Orchestration effectiveness | Tasks correctly completed or correctly blocked | Dependency graphs with a failing branch |
| Verification efficiency | Checks executed against checks required | Mapped and unmapped change sequences |
| Evidence integrity | Seeded tampering detected; false reuse count (target 0) | Altered logs, moved heads, forged handoffs |
| Context preservation | Requirements still met after a session boundary | Forced mid-task handoff |
| Cross-provider continuity | Success without repeated finished work | Switch provider at a fixed checkpoint |
| Failure recovery | Recovered without data loss or false pass | Kill scheduler or worker at set points |
| Retry efficiency | Attempts per accepted task; wasted attempts | Flaky and permanently failing checks |
| Resource utilization | Wall, active and idle time; peak memory | Contended resources |
| Token and cost efficiency | Totals per successful task, **only where observable** | Pinned-model task corpus |
| Autonomous execution | Human interventions per run, by type | Multi-phase assignment |
| Process overhead | Administrative time, unnecessary retries and redundant checks per accepted task | Same work under different [execution profiles](../FUTURE_IMPLEMENTATIONS.md#fi-14-adaptive-development-methodology-engine) |
| Security and authorization | Unauthorized actions prevented | Injection, scope escape, approval forgery |
| Requirements compliance | Requirements with a passing check | PRD with hidden acceptance tests |
| Deliverable quality | Independent rubric score, blinded | Reports, features, automations |
| Domain adaptability | Domains passing on an unchanged core | Software, synthetic business workflow, research |

## Comparisons

| Arm | Note |
|---|---|
| Ordinary AI-assisted development, no harness | The baseline |
| Master Harness V1 | Predecessor; its repository is private, so outsiders cannot reproduce this arm |
| Master Harness V2 | Pinned commit |
| Future releases | Same corpus version |
| Models and reasoning levels | Exact model ID recorded; change one factor at a time |
| Native against integrated components | For example Python against Rust, or native against Haystack retrieval |

## Method

1. **Predeclare** the question, arms, primary metric, smallest difference worth acting on and exclusions.
2. **Standardize fixtures:** versioned repositories and data pinned by hash, each with written requirements.
3. **Judge independently:** an acceptance oracle the system under test cannot read or edit. The harness's
   own verdict is evidence, not the oracle.
4. **Repeat:** at least 5 runs per arm and task to explore and 10 or more before acting, interleaved in
   random order. Report median, spread and a confidence interval. Overlap means "inconclusive".
5. **Count everything:** planning, review, rework and failed runs. Report owner setup time separately, and
   cold and warm runs separately.
6. **Publish evidence:** versions, commit, settings, raw sanitized records and scripts.
7. **Never fill gaps:** unobservable tokens or cost are recorded as unknown.

A cheaper arm that loses on success, requirement coverage, regressions or verification quality is not an
improvement. No single composite score is proposed: it would hide exactly those trade-offs. Runs that use a
subscription or paid API are started only by the owner.

**Always label results** as *synthetic* or *real project*, and never average the two.

## Related: Agent Profiler

[Agent Profiler](https://github.com/jenozu/agent-profiler) is a separate, local-first profiling project.
As of 2026-12-30 it is in **planning, with no application code**; its local discovery step is waiting on the
owner ([status](https://github.com/jenozu/agent-profiler/blob/231804fbac71a8264f0e19e810d473cd7ce9ae8f/STATUS.md)).
It has published a
[benchmark strategy](https://github.com/jenozu/agent-profiler/blob/231804fbac71a8264f0e19e810d473cd7ce9ae8f/docs/benchmarks/BENCHMARK-STRATEGY.md),
which the method above draws on, and a
[read-only integration design](https://github.com/jenozu/agent-profiler/blob/231804fbac71a8264f0e19e810d473cd7ce9ae8f/docs/architecture/MASTER-HARNESS-INTEGRATION.md).
One gap it identifies: the harness session ID is not the provider's session ID, so exact session-to-task
matching would need a later harness change.

## Acceptance objectives for the suite itself

1. A third party can reproduce the synthetic results from a clean clone.
2. Seeded defects in the harness (false reuse, lost check) make the relevant category fail.
3. Two identical arms show no significant difference.
4. Every published number links to raw records and names its commit.
