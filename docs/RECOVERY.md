# Recovery

**Usual answer:** `.\Resume-Harness.ps1 -Project <dir>` (`harness resume`). Committed state is in SQLite (WAL,
full sync). Accepted work is never redone; valid evidence is reused only after its digest and logs check out.

| Event | What happens / what to do |
|---|---|
| Restart, crash, closed terminal, shutdown | resume: runs whose runner is gone become INTERRUPTED (never passed); SCRIPT tasks re-run |
| A check's process outlived the crash | its run stays RUNNING and is listed as `orphaned_runs` by `harness reconcile`; the task is not re-verified until that process group ends (stop it, or wait) |
| AI process died | recovered automatically when its pid **and start time** say it is gone (a reused pid does not count as alive) |
| Lease expired but worker still alive | claim becomes stale; never reassigned. Stop the worker, then `harness recover <task> --confirm-stopped` |
| Usage limit | automated: detected, work kept, the adapter cools down, another adapter takes over from persisted state |
| Task too large for one session | hand off with `status: "continue"`; the next session continues in the same worktree |
| Claude ↔ GPT | see AGENT_PROTOCOL; `harness export` includes a per-task `continuation` block |
| Worktree at an unexpected commit or path occupied | the claim is refused, the task BLOCKED and the worktree **quarantined untouched**: `harness quarantine list`, inspect, then `harness quarantine resolve <id>` (owner) and `task retry` |
| Candidate moved during or after verification | result discarded / acceptance refused; the task goes back to verification or BLOCKED with the reason |
| Handoff written but not collected | resume reads the worktree outbox |
| Interrupted publication | handoffs are transactional: accepted entirely or not at all; submit again |
| Task BLOCKED | `harness task show <task>`, fix the cause, `harness task retry <task>` (owner) |
| Shared contract conflict | the integration task blocks naming the contract; add a task that reconciles them |
| CI outage | local checks still run; release checkpoints stay VERIFIED (not accepted) until hosted checks are readable and green |
| Uncommitted work | never removed; listed by `recover` and in `harness export` |

## Database
- `harness backup` regularly. `harness doctor` checks integrity, the event chain, schema version and the owner key.
- Schema upgrades back the database up first (`state.db.v<N>.<time>.bak`) and run in one transaction with
  integrity and foreign-key checks; a failure rolls back and leaves the old schema working.
- `harness restore <backup.db>` (owner) validates the backup (integrity, schema, event chain), keeps the
  current database beside it, then restores. Run `harness reconcile` afterwards.
- Without a backup, `harness import <export.json>` into a fresh state recovers branch references only;
  everything is re-verified, because an export is not authoritative.
