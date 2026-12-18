# Getting started

## Onboard an existing project
1. `harness init -C <project>` creates `.harness/` and changes nothing else.
2. `harness discover --write` writes `inventory.json` and `commands.proposed.json`. Nothing is executed.
3. Copy the commands you approve into `commands.json`.
4. Write `plan.json` (see [TASK_SCHEMA](TASK_SCHEMA.md)). Shortcuts:
   - `harness plan import ROADMAP.md` drafts `plan.draft.json` from headings and unticked boxes. Every task
     starts as HUMAN, and ticked boxes are listed as unverified, never as accepted.
   - `harness plan packet PRD.md` prints an assignment for a planning agent.
5. `harness validate`, then `harness trust` (lists what you authorise; type `trust`).
6. Commit `.harness/*.json` if you want the plan shared. State and logs are git-ignored.
7. `harness start`.

## Automatic phase progression
`harness start` keeps going until nothing can move: it runs SCRIPT tasks, verifies handoffs, accepts, unlocks
downstream tasks and dispatches the next ones. A blocked task or pending decision stops only what depends on
it. It returns when everything is accepted (exit 0) or something needs a person or a new agent session
(exit 3, with the reason per task).

For hands-off runs configure a process adapter ([PROVIDER_ADAPTERS](PROVIDER_ADAPTERS.md)). With none, the
loop is: `harness start` → give each packet to an agent → `harness start`.

## Everyday commands
`status`, `next`, `approvals list`, `pause`, `resume`, `dashboard`, `metrics`, `backup`, `doctor`.
Add `--json` for machine output and `-C <dir>` to point at a project. `start --dry-run` shows what would run.

Exit codes: 0 ok · 1 failure · 3 blocked or refused · 4 invalid configuration or usage · 5 interrupted or paused.

A phase is complete only when every task in it is COMPLETED. The project is complete when all are.
