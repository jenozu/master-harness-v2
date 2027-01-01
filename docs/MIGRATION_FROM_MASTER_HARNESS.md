# Migration from master-harness (v2.x)

Do not run both on one branch.

1. Finish or park in-progress tasks. Keep `.taskmaster/` in git history.
2. `harness init`, `harness discover --write`.
3. `harness migrate .taskmaster/tasks/tasks.json` converts the Task Master file into
   `.harness/plan.draft.json`, `commands.proposed.json` and `migration-report.json`. Nothing is executed or
   trusted. **No prerequisite is dropped** (QA03-F04): a prerequisite that V1 marks `done` or `cancelled`, or
   that does not exist, becomes a blocking HUMAN placeholder task with the same id ("confirm V1 work still
   holds", "decide about cancelled prerequisite", "resolve missing reference"); dependents do not start until
   you approve it or deliberately edit the draft. The report lists `imported_as_done_unverified`,
   `imported_as_cancelled` and `missing_references` separately. Subtasks become tasks (`T4.2`). `check`/`verify` argument lists become proposed commands
   (refused shapes are reported). Agent tasks get a placeholder `files: ["**"]` scope and, without a
   runnable check, `review: true`; `migration-report.json` lists every such item under `review_needed`.
4. Review, copy into `plan.json`/`commands.json`, `harness validate`, `harness trust`.

| master-harness | here |
|---|---|
| `runner: script` + `check` | `type: SCRIPT` + `verify` command ids |
| `.taskmaster/checks.json` allow prefixes | exact argv in `commands.json` |
| `human: true` / `queued` | `type: HUMAN` (queued-placeholder behaviour has no equivalent: split the task) |
| `review: true` | `review: true` |
| builder ladder by `complexity` | `routing` from `complexity` to adapters |
| `/run-phase` | `harness start` |
| `merge_gate.py`, `deliver` | **no equivalent**: merge yourself or keep your existing gate |
| `manual-checks` | HUMAN tasks |

Also not carried over: stack rule/skill library, dev-server helper, VPS kit.
