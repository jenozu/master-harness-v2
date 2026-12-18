# Migration from master-harness (v2.x)

No automatic converter for `tasks.json`; do not run both on one branch.

1. Finish or park in-progress tasks. Keep `.taskmaster/` in git history.
2. `harness init`, `harness discover --write`.
3. Run `harness plan import` on a checklist of the open tasks, or give a planning agent `tasks.json`.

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
