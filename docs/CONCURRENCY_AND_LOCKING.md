# Concurrency and locking

- A claim is one `BEGIN IMMEDIATE` transaction: state check, lock check, generation increment, insert. A unique
  index allows one live claim per task.
- Claims carry agent, session, generation (fencing token), times, lease, repository, branch, worktree, base.
- Locks: the task's file globs, its `resources`, matching `shared_resources`, and SCRIPT command resources.
  Glob overlap is judged conservatively and case-insensitively.
- A task sharing files with an unfinished candidate waits, then builds on top of it.
- Each task has its own branch `harness/<project>/<task>` and worktree. The harness never deletes, resets or
  force-pushes; remove finished worktrees yourself with `git worktree remove`.
- Expired lease: the claim turns *stale* and keeps its locks. It is reassigned only after proof the process
  is gone or `harness recover <task> --confirm-stopped`.
- One scheduler per project at a time.

**Limits:** file ownership is enforced when work is handed in, not while it is written. Nothing stops a process
with your user rights from writing anywhere. Run untrusted agents in a sandbox or separate account.

Evidence: `tests/test_concurrency.py` (six processes race for one task), `Stress` in `tests/test_end_to_end.py`.
