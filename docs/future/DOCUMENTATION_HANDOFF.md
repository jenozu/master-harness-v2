# Documentation handoff: README modernization (DOC.01)

Date: 2026-12-30. Documentation only: no source, test, dependency, CI, security-policy or acceptance-criteria
change. **Do not merge this pull request while V2.0 acceptance is open** (see question 1).

## Delivered

| File | Content |
|---|---|
| `README.md` | Positioning, problems, current capabilities and evidence level, measured results, install, limits, roadmap summary |
| `docs/FUTURE_IMPLEMENTATIONS.md` | Expanded register and roadmap: approved, candidate and conceptual items, dependencies, acceptance objectives |
| `docs/future/PLATFORM_ARCHITECTURE.md` | Twelve proposed components, diagram, agent factory, security principles |
| `docs/future/HAYSTACK_EVALUATION.md` | Bounded Haystack review and native, reuse or optional comparison |
| `docs/future/INTEGRATIONS.md` | Context7, Rust, Otari, MCP, ACP, REST, SDK, Thunderbolt |
| `docs/future/BENCHMARK_SUITE.md` | Proposed benchmark categories, comparisons and method; Agent Profiler |
| `docs/future/DOCUMENTATION_HANDOFF.md` | This file |

The branch is based on `docs/future-implementations` (`22a9e39`), so it includes the commit from
[PR #8](https://github.com/jenozu/master-harness-v2/pull/8) and extends the same file. PR #8 was not modified.
FI-01 to FI-08 keep their numbers.

## Sources

| Source | Checkpoint | Status verified |
|---|---|---|
| Implementation, docs, release records | `build/v2` `ce4741de93964818259e74bcf9514fa051587041` | Draft PR #1, open, unmerged |
| Future implementations | `22a9e39b6aaa3031ee644a34164ebcfcf5f66268` | Draft PR #8, open |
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
2. **License.** The repository is public with no license file. Which license, if any? This affects the
   open-source contributor audience.
3. **PR #8.** Close it in favour of this one, or merge it first?
4. **Stale release records.** `docs/STATE.md`, the REL.01 report and Windows acceptance steps say `main` is not
   protected, and the PR #1 description shows CI as pending. Both have since changed. They were left as they
   are.
5. **QA coverage.** No independent QA pass ran at `ce4741d` itself. Is the existing scoped evidence, plus
   hosted CI and the desktop trial, sufficient?
6. **Version placement.** None of FI-01 to FI-13 has an approved version beyond the existing V2.1 commitments.
7. **Dependencies.** Any Haystack, Rust or gateway work needs an exception to the standard-library policy.
8. **Minor inconsistency.** `harness/__init__.py` still says "Standard library only" (already recorded as an
   open item in REL.01).
