# Acceptance matrix

**Final acceptance: NOT GRANTED.** Statuses below are the author's own claims from the author's own tests,
on Windows only. An independent audit (`docs/AUDIT_ASSIGNMENT.md`) and the owner decide acceptance.

Run: `python -m unittest discover -s tests` (55 tests; last local run at `f905698`: 55 passed, 0 failed, 0
skipped). Hosted CI (draft PR #1, one run, public repo so no billed minutes): run 50208513420 on `0fcdee0`: ubuntu-latest 55/55 (11 s), macos-latest 55/55 (66 s), windows-latest 55/55 (90 s), Python 3.12, 0 skipped.

V = passes its test · P = partly demonstrated · U = not verified

## §32 mandatory tests
| Requirement | | Evidence (test) / gap |
|---|---|---|
| Two workers, one claim | V | `two_processes_racing` (6 processes) |
| Independent tasks claimable | V | `independent_tasks_claimed_independently` |
| Overlapping scopes / shared resources | V | `overlapping_scopes`, `named_shared_resource`, `Stress` |
| Expired claims recovered safely | V | `expired_claim_is_not_reassigned` |
| Stale agent cannot overwrite | V | `stale_agent_cannot_publish` |
| Concurrent updates don't corrupt | P | threads in one process only, not multi-process writes |
| Independent tasks run concurrently | P | simultaneous claims shown; overlap in time not measured |
| Dependents wait for correct state | V | `dependency_waits`, `pending_human_task` |
| Cycles, missing dependencies rejected | V | `cycles_missing_dependencies` |
| Blocked stream doesn't stop others | V | `blocked_workstream` |
| No premature acceptance | V | `blocked_workstream`, `review_must_be_independent` |
| Pass / fail / timeout evidence | V | `pass_fail_timeout` |
| Unauthorised command refused | V | `unapproved_commands` |
| Skipped mandatory never passes | V | `skipped_or_missing`, `platform_restricted` |
| Full logs kept; reuse; no false attribution | V | `reuse_only_while`, `dirty_tree` |
| Crash keeps state; restart resumes; no duplicates | V | `crash_mid_execution` |
| Interrupted never successful | V | `crash_mid_execution` |
| Usage limit preserves; replacement resumes | V | `usage_limit_preserves` (simulated) |
| Uncommitted work preserved | V | `expired_claim`, `usage_limit_preserves` |
| Handoff → validate → verify → advance → dispatch | V | `EndToEnd`, `ProcessAgents` (fake CLI) |
| Approval pauses only affected work | V | `EndToEnd`, `agents_cannot_authorise` |
| Docs-only, component, contract, fallback | V | `selection_and_conservative_fallback` |
| Lockfile invalidates evidence | V | `lockfile_change_invalidates` |
| Final acceptance runs all mandatory | V | `final_acceptance_runs_every_mandatory_check` |
| Branch protection not bypassed | P | cannot merge; lists hosted checks; never reads protection |
| Traversal, unapproved command, stale handoff | V | `path_traversal`, `out_of_scope` |
| Secrets not in logs | P | known patterns and passed variables only |
| Agents cannot self-authorise | P | refuses agent sessions; a hostile local process can |
| Agent's word not accepted | V | `agent_claims_of_passing_tests` |
| End-to-end synthetic project | V | `examples/demo/run_demo.py` |

## §36 completion criteria
| # | Criterion | |
|---|---|---|
| 1-8 | Application, engine without AI, claims, isolation, handoffs, progression, approvals, recovery | V (Windows) |
| 9 | Claude↔GPT handoff | P: documented and tested with two mock adapters; no real model |
| 10 | CI planning and evidence reuse | V |
| 11 | Acceptance tests demonstrate the above | P: see P rows |
| 12-13 | Docs; limitations | V / recorded, not independently checked |
| 14 | Reproducible end-to-end demo | V |

## Remaining for acceptance
1. ~~Hosted run on Windows, Linux and macOS~~ done (see above).
2. Independent audit; fix or waive its findings.
3. Owner trial with a real agent CLI, including a cross-provider handoff.
4. Owner acceptance.

## Known specification gaps (not built)
- §7, §9: no task resource estimate or checkpoint field; no command resource class or verification method.
- §14: one schema version, so upgrading an old database is untested.
- §18: no automatic continuation of an oversized task.
- §21: CI plan explains selections; per-task omissions are only listed as deferred.
- §24: no batching of related decisions; approval `restrictions` is never set; no per-repository policy.
- §26: shared contract versions are not tracked as such.
- §29: dashboard shows failed runs, not passing evidence.

## Implemented but untested
Merge-conflict blocking (§13); `import` through the CLI; `pip install -e .`; `agents reset`, `backup`,
`export`, `evidence show` as CLI commands; the dashboard's long-running server mode.
