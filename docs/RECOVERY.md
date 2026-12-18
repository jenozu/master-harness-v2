# Recovery

**Usual answer:** `.\Resume-Harness.ps1 -Project <dir>` (`harness resume`). Committed state is in SQLite (WAL,
full sync). Accepted work is never redone; valid evidence is reused.

| Event | What happens / what to do |
|---|---|
| Restart, crash, closed terminal | resume: dead runs become INTERRUPTED (never passed), SCRIPT tasks re-run |
| AI process died | with a known pid: recovered automatically. Manual session: `harness recover <task> --confirm-stopped` |
| Usage limit | automated: detected, work kept, another adapter takes over. Manual: release, claim with the other agent |
| Claude ↔ GPT | see AGENT_PROTOCOL |
| Handoff written but not collected | resume reads the worktree outbox |
| Interrupted publication | handoffs are transactional: accepted entirely or not at all; submit again |
| Task BLOCKED | read `harness task show <task>`, fix cause, `harness task retry <task>` |
| Shared contract conflict | the task blocks naming the files; add an integration task that owns them |
| CI outage | local checks still run; hosted requirements stay outstanding |
| Uncommitted work | never removed; listed by `recover` |

**Database:** `harness backup` regularly. `harness doctor` runs integrity checks. To restore, copy a backup
over `.harness/state.db` with the harness stopped (delete `state.db-wal`/`-shm`). Without a backup,
`harness import <export.json>` into a fresh state recovers branch references only; everything is re-verified,
because an export is not authoritative.
