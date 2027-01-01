# Acceptance matrix

**Final acceptance: NOT GRANTED.** Only the owner grants acceptance. Statuses are backed by executed tests;
hosted results and their exact SHAs are in `docs/remediation/HOSTED_CI.md`, independent verification in
`docs/remediation/INDEPENDENT_VERIFICATION.md`.

Run: `python -m unittest discover -s tests`. Evidence comes in four kinds, which do not substitute for each other:

| Kind | State |
|---|---|
| Hosted, current | Required at the final SHA: Linux Python 3.10 and 3.12, Windows Python 3.12, and `required`. See PR #1 |
| Historical | Earlier local and hosted runs at earlier SHAs (`docs/remediation/HOSTED_CI.md`, `final-corrections/`). Not acceptance of the current commit |
| Windows desktop | **Not executed** at this code (`docs/remediation/release-preparation/WINDOWS_ACCEPTANCE.md`) |
| Real provider (Claude Code, Codex) | **Not executed** |

macOS is outside V2.0 (owner decision D.03); no macOS compatibility is claimed. The harness also verifies itself: the repository's own `.harness/` tier-4 `REGRESSION` task
ran under the harness at `a4876f7` (106/106 at that commit, network namespace enforced, verification PASSED at that exact
commit).

V = passes its test · P = partly demonstrated · U = not verified

## §32 mandatory tests
| Requirement | | Evidence (test) / gap |
|---|---|---|
| Two workers, one claim | V | `two_processes_racing` (6), `test_twenty_processes_race_for_one_task_and_exactly_one_wins` (20 OS processes) |
| Independent tasks claimable | V | `independent_tasks_claimed_independently` |
| Overlapping scopes / shared resources | V | `overlapping_scopes`, `named_shared_resource`, `Stress` |
| Expired claims recovered safely | V | `expired_claim_is_not_reassigned`, `test_expired_lease_of_a_live_worker_is_never_reassigned`, `test_a_reused_pid_does_not_keep_a_dead_workers_claim` |
| Stale agent cannot overwrite | V | `stale_agent_cannot_publish` |
| Concurrent updates don't corrupt | V | 20- and 6-process races on separate connections; `Stress`; integrity checked |
| Independent tasks run concurrently | P | simultaneous claims by parallel processes shown; overlap in time not measured |
| Dependents wait for correct state | V | `dependency_waits`, `pending_human_task` |
| Cycles, missing dependencies rejected | V | `cycles_missing_dependencies` |
| Blocked stream doesn't stop others | V | `blocked_workstream` |
| No premature acceptance | V | `blocked_workstream`, `review_must_be_independent` |
| Pass / fail / timeout evidence | V | `pass_fail_timeout` |
| Unauthorised command refused | V | `unapproved_commands` |
| Skipped mandatory never passes | V | `skipped_or_missing`, `platform_restricted` |
| Full logs kept; reuse; no false attribution | V | `reuse_only_while`, `dirty_tree`, `Evidence.*`, `ExactCheckpoint.*` |
| Crash keeps state; restart resumes; no duplicates | V | `crash_mid_execution` (with orphan handling), `test_restart_repeats_no_valid_work` |
| Interrupted never successful | V | `crash_mid_execution` |
| Usage limit preserves; replacement resumes | V | `usage_limit_preserves`, `test_claude_exhausted_then_codex_resumes_from_persisted_state_alone` (mock providers, fresh instance) |
| Uncommitted work preserved | V | `expired_claim`, `usage_limit_preserves` |
| Handoff → validate → verify → advance → dispatch | V | `EndToEnd`, `ProcessAgents` (fake CLI) |
| Approval pauses only affected work | V | `EndToEnd`, `agents_cannot_authorise` |
| Docs-only, component, contract, fallback | V | `selection_and_conservative_fallback` |
| Lockfile invalidates evidence | V | `lockfile_change_invalidates` |
| Final acceptance runs all mandatory | V | `final_acceptance_runs_every_mandatory_check` |
| Branch protection not bypassed | V / Owner | `HostedGate.*` (required checks, rules, exact SHA, fail closed); `PublishingIsolation.*`; enabling protection is owner action O-02 |
| Traversal, unapproved command, stale handoff | V | `path_traversal`, `out_of_scope` |
| Secrets not in logs | V | `Secrets.*`, agent-log redaction test (pattern/value based; residual in SECURITY_MODEL) |
| Agents cannot self-authorise | V | `OwnerAuthorization.*`: signatures over exact scope/checkpoint; same-OS-user tampering is a documented residual |
| Agent's word not accepted | V | `agent_claims_of_passing_tests` |
| End-to-end synthetic project | V | `examples/demo/run_demo.py` |

## §36 completion criteria
| # | Criterion | |
|---|---|---|
| 1-8 | Application, engine without AI, claims, isolation, handoffs, progression, approvals, recovery | V by tests; Windows desktop trial outstanding |
| 9 | Claude↔GPT handoff | P: tested with two mock providers across separate harness instances from persisted state alone; no real model (owner action O-04) |
| 10 | CI planning and evidence reuse | V |
| 11 | Acceptance tests demonstrate the above | P: see P rows |
| 12-13 | Docs; limitations | V / recorded, not independently checked |
| 14 | Reproducible end-to-end demo | V |

## Remaining for acceptance
1. Owner review of `docs/remediation/` and independent reassessment (`docs/remediation/REASSESSMENT_INSTRUCTIONS.md`).
2. Owner trial with a real agent CLI, including a cross-provider handoff (O-04).
3. Owner acceptance (O-05).

## Specification gaps after remediation
- §7: `estimate` is stored and shown, not used for scheduling.
- §25: no OS sandbox for same-user agents (documented residual; owner decision O-01).
- §33: no token or cost figures (by design).
- §34: the harness verifies its own regression suite; it did not orchestrate the remediation itself.
