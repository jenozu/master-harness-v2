# Documentation handoff: README modernization (DOC.01)

Date: 2026-12-30. Documentation only: no source, test, dependency, CI, security-policy or acceptance-criteria
change. **Do not merge this pull request while V2.0 acceptance is open** (see question 1).

## Delivered

| File | Content |
|---|---|
| `README.md` | Positioning, problems, current capabilities and evidence level, measured results, install, limits, roadmap summary |
| `docs/FUTURE_IMPLEMENTATIONS.md` | Expanded register and roadmap: approved, candidate and conceptual items, dependencies, acceptance objectives, including FI-14 adaptive methodology |
| `docs/future/PLATFORM_ARCHITECTURE.md` | Twelve proposed components, diagram, agent factory, security principles |
| `docs/future/HAYSTACK_EVALUATION.md` | Bounded Haystack review and native, reuse or optional comparison |
| `docs/future/INTEGRATIONS.md` | Context7, Rust, Otari, MCP, ACP, REST, SDK, Thunderbolt |
| `docs/future/BENCHMARK_SUITE.md` | Proposed benchmark categories, comparisons and method; Agent Profiler |
| `docs/future/DOCUMENTATION_HANDOFF.md` | This file |

This pull request supersedes [PR #8](https://github.com/jenozu/master-harness-v2/pull/8), which the owner
authorized closing on 2026-12-30. It includes that branch's commit (`22a9e39`). PR #8 changed one file and had
no comments or reviews. Its vision, release boundary, FI-01 to FI-08 scope text, architectural relationship,
Otari source note and sequencing order are all in `docs/FUTURE_IMPLEMENTATIONS.md`; only the research
publication status was updated. The branch `docs/future-implementations` is kept.

## Repository status, checked 2026-12-30

| Item | Observed |
|---|---|
| `main` (`1bfad70`) | Branch-protected: status check `required`, enforced for everyone |
| `build/v2` (`ce4741d`) | Not branch-protected; release checkpoint unchanged |
| Hosted CI [run 52625906133](https://github.com/jenozu/master-harness-v2/actions/runs/52625906133) at `ce4741de93964818259e74bcf9514fa051587041` | Success: `changes`, Ubuntu 3.10 and 3.12, Windows 3.12, `required` |

`docs/STATE.md`, the REL.01 records and the PR #1 description predate these results and were not edited.

## Outstanding owner decision: licensing

The repository is public and has no license file. No license has been selected or added. It needs deciding
before outside reuse or contributions are invited.

## Current priority (owner direction, 2026-12-30)

V2.0 Windows desktop acceptance, real-provider execution testing and final release verification. All future
initiatives, FI-01 to FI-14, remain proposals until V2.0 is finalized and tested in practice. No release
acceptance requirement was changed.

## Sources

| Source | Checkpoint | Status verified |
|---|---|---|
| Implementation, docs, release records | `build/v2` `ce4741de93964818259e74bcf9514fa051587041` | Draft PR #1, open, unmerged |
| Future implementations | `22a9e39b6aaa3031ee644a34164ebcfcf5f66268` | PR #8, superseded by this one |
| Context7 study | `a418136539b29dff96b402fe4be0c8a913a4d41e` | Published, draft PR #7; feasibility only |
| Rust study | `ae9438880fa68786d59865c0ce6607d82b5c7554` | Published, draft PR #6; feasibility and Python baselines only |
| QA.01, QA.02, QA.03, QA.04 reports | `dd72833`, `025d059`, `8b90ea9`, `3755259` | Published, draft PRs #3 to #5; QA.04 on its branch |
| Independent comparative audit | `5bfe353` | On `audit/independent-comparison` |
| Agent Profiler | `231804f` (`planning/pl-00-02-local-discovery`) | Planning only; no application code; step waiting on owner |
| Haystack, Otari, Context7, Thunderbolt | Public pages, 2026-12-30 | Documentation and announcements; nothing installed or tested |

The Haystack evaluation and evaluator pages, Context7 pricing and Thunderbolt were seen only as search
excerpts, not read in full. Check them before relying on those details.

## Claims and how they were checked

**Checked while writing**

- Hosted run 52625906133 at `ce4741d`: `changes`, three test jobs and `required` all succeeded.
- `examples/demo/run_demo.py` on a scratch copy of `ce4741d`, Linux, Python 3.13: completed 9/9 with mock
  providers.
- `harness --help`, `init`, `discover --write`, `validate` and `status` on a throwaway repository. `owner init`,
  `trust` and `start` from the quick start were **not** run.
- `git diff`: `harness/` changed in `executor.py` and `incremental.py` from `46401cf` to `06679b7`, and not from
  `06679b7` to `ce4741d`.
- 189 test cases load at `ce4741d`. They were counted, **not run**.
- `main` is branch-protected and requires `required`.

**Reported from published evidence, not re-run**

- QA verdicts and their test runs.
- Incremental benchmark figures (QA.02), V1/V2 comparison, Rust baselines.

**Proposed, not implemented:** everything under `docs/future/` and every candidate or conceptual item.

**Not run:** the application test suite (documentation-only change) and any real provider.

## Unresolved questions for the owner

1. **Merge timing.** Windows acceptance pins the head of `build/v2`. Merging documentation into it moves that
   head. Merge after acceptance, or repeat the release checks at the new SHA.
2. **License.** See above.
3. **QA coverage.** No independent QA pass ran at `ce4741d` itself. Is the existing scoped evidence, plus
   hosted CI and the desktop trial, sufficient?
4. **Version placement.** None of FI-01 to FI-14 has an approved version beyond the existing V2.1 commitments.
5. **Dependencies.** Any Haystack, Rust or gateway work needs an exception to the standard-library policy.
6. **Minor inconsistency.** `harness/__init__.py` still says "Standard library only" (already recorded as an
   open item in REL.01).
