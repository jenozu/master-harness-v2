# QA.03 findings


### QA03-F01 — Active scheduler stops after 500 cycles

**High; release-blocking.** Affects §§17,18,19,27,28,32. Source: [scheduler.py lines 23–55](https://github.com/jenozu/master-harness-v2/blob/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc/harness/scheduler.py#L23-L55), `cmd_start`/`cmd_resume` in cli.py.

`run(max_cycles=500)` counts ordinary idle process observations as cycles. It returns after that count even when an automated agent is still running. The CLI calls this default and exposes no cycle-budget setting or explicit budget-exhausted explanation. At 0.5 seconds per idle observation, it permits roughly 250 seconds of idle waiting plus cycle overhead, while adapter timeout defaults to 3600 seconds. It clears `scheduler_pid`, returns BLOCKED, and leaves the live worker claim/session outstanding. Without a coordinator, a later handoff cannot advance downstream work until another invocation.

Executed `test_scheduler_default_budget_exits_with_running_agent`: the actual default 500 iterations ran with sleep patched to avoid waiting. Result: 499 wait calls; task A RUNNING; adapter still running; outcome blocked; scheduler owner null. This establishes the counter/control flow, not a measured 250-second wall-clock provider trial.

Correction: separate no-progress retry/cycle protection from waiting on known live processes. Continue observation until completion, pause, explicit wall-time/budget policy, timeout, or infrastructure failure. If an intentional budget is reached, report it explicitly and leave a recoverable watcher/continuation contract. Test a process lasting beyond the old boundary and verify automatic handoff collection and downstream dispatch without a second start.

### QA03-F02 — Manifest command resources are not locked during AGENT verification

**High; release-blocking.** Affects §§10–12,17,32. Source: [core.py lines 188–198](https://github.com/jenozu/master-harness-v2/blob/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc/harness/core.py#L188-L198), core.run_checks/verify; scheduler.cycle; executor.run.

`_wanted_locks` imports command `resources` only for SCRIPT task claims. AGENT verification occurs after its implementation claim ends, with no command-resource acquisition in `verify`, `run_checks`, or executor.run. Parallel verification jobs can therefore use the same named test database or local port simultaneously despite a manifest declaration.

Executed two independent implemented AGENT tasks, both checking a command with `resources:["test-database"]` and `resource_class:"database"`. The disposable script uses an exclusive filesystem marker to model exclusive database ownership. One run acquired it; the other printed RESOURCE_COLLISION and exited 9. The scheduler completed one task and blocked the other on an avoidable failed check.

Correction: acquire/release transactional resource reservations at command execution/verification lifetime for every task type and direct check entry point. Contention must defer execution, not consume a task failure attempt. Account for widened/tier-added checks. Verify same-resource serialization and distinct-resource overlap with targeted fixtures. Adding duplicate task resources manually is a configuration workaround, not fulfillment of command-level ownership.

### QA03-F03 — Pause with cancellation leaves automated worker alive

**High; release-blocking.** Affects §§10,19,27,28. Source: scheduler.run lines 39–41; scheduler.collect cancellation branch; [cli.py lines 218–230](https://github.com/jenozu/master-harness-v2/blob/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc/harness/cli.py#L218-L230).

`pause --cancel-running` sets both paused and cancel_requested. The run loop checks paused and exits before collect can call adapter.cancel. A process can continue writing after the owner requested cancellation and received a paused result.

Executed an actual ProcessAdapter child sleeping for 20 seconds. At a cycle boundary, set exactly the same two metadata flags as the CLI. Scheduler returned paused/exit 5 while adapter status remained running. The fixture then explicitly killed and waited for its own disposable child.

Correction: handle cancel_requested before the paused early exit, stop and reap supported workers, record outcomes, and preserve claims conservatively if termination cannot be proved. Plain pause may intentionally leave work running, but cancellation must differ. Test child and supported descendant termination and subsequent resume. Windows descendant behavior must remain explicit until demonstrated.

### QA03-F04 — V1 converter silently removes prerequisites

**High; release-blocking for migration and mandatory specification deficiency.** Affects §§3,7,14,27,30. Source: [discover.py lines 234–244](https://github.com/jenozu/master-harness-v2/blob/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc/harness/discover.py#L234-L244), docs/MIGRATION_FROM_MASTER_HARNESS.md; tests/test_migration_v1.py.

The converter drops completed V1 tasks from the executable plan and removes every dependency on them. It also removes references to missing tasks. Documentation says completed tasks are done-but-unverified and are not treated as satisfied prerequisites, but removing their edges has the same scheduling effect as satisfying them. Missing references never reach the graph validator.

Executed input: T1 status done; open SCRIPT T2 depends on T1 and nonexistent T99. Output: only T2, depends_on empty, review_needed empty, T1 listed done-unverified in the report. After ordinary synthetic trust of that draft, T2 reached COMPLETED without prerequisite re-verification or missing-reference resolution. The current migration test explicitly expects the dependency deletion, so its green result cannot establish the stronger documented safety property. The converter writes an untrusted draft and requires owner review, which limits exposure; it does not justify silently losing constraints.

Correction: retain unresolved prerequisite edges with re-verification placeholder tasks or explicit blocking migration decisions. Report every missing reference and do not erase it to make validation pass. Preserve cancellation separately from completion and make any intentional pruning visible and owner-selected. Test done, cancelled, missing, parent/subtask and mixed prerequisite cases; no dependent dispatch until each retained requirement is resolved.

### QA03-F05 — Phase graph cycles are missed through empty phases

**Medium; mandatory specification deficiency.** Affects §§7,15,17,32. Source: [graph.py lines 10–40](https://github.com/jenozu/master-harness-v2/blob/f7aaebcb7ed5265ea2c72790ea76f0ea0e75f6dc/harness/graph.py#L10-L40).

Validation checks phase reference existence, but runs cycle detection only over tasks after expanding immediate phase dependencies. A cyclic phase graph with an empty phase can lose the cycle during expansion.

Executed phases 1→2 and 2→1, with task A only in phase 1. Project construction succeeded; validate_graph returned []; A became READY. This is not the task-cycle case already covered by existing tests.

Correction: validate phase and task DAGs independently; reject phase self-cycles and cycles containing empty phases before task expansion. Define empty-phase readiness and transitive ordering explicitly. Reject duplicate phase identifiers rather than silently replacing definitions if that behavior is addressed in the same focused validation change.

No unrelated optional enhancement is required to close this report. Arbitrary exception handling, strict context budgets and richer telemetry are not promoted into confirmed release blockers without targeted evidence.

