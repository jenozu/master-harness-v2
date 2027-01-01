# Finding-by-finding correction and evidence matrix

Audit: `audit/independent-comparison` @ `5bfe353`, `docs/audits/INDEPENDENT_COMPARATIVE_AUDIT.md` (341 lines,
read in full). Candidate A audited at `dc43d5e` (= `build/v2` head when remediation began; no changes had
been made since the audit). Evidence classes: **executed** = test run locally in this session (Linux,
Python 3.13 and 3.10); **hosted** = GitHub Actions run (see `HOSTED_CI.md`); **source** = inspection only.

## Independent validation of the audit

| Finding | Applies to A? | My validation | Evidence |
|---|---|---|---|
| SEC-01 unrestricted task completion | B only | Agree for B. A has no raw state CLI; `state.move` checks role, but `task retry` relied only on the env guard — corrected too | source: A `cli.py` `cmd_task`; `state.py` |
| SEC-02 command approval is a caller Boolean | B only | Agree for B. A's manifest trust was a bare hash in `meta` that any writer could set — corrected by signing | source: A `core.trust` |
| SEC-03 capabilities are metadata, not boundaries | A and B | Agree. Also confirmed: a command could run `git push` with your credential helper | source: A `executor.environment` passed HOME and no git isolation, so git in a command used your config and credential helpers; the new regression was not run against `dc43d5e` |
| SEC-04 human identity not authenticated | A | Agree. `decide` accepted any non-agent string as approver | source + executed regression |
| SEC-05 secrets in adapter logs | A | Agree. `ProcessAdapter.submit` wrote raw output to disk | source |
| SEC-06 hosted checks not a gate | A | Agree | source |
| SEC-07 changed test script gives false green | A | Agree; `pinned_files` was opt-in | executed regression |
| COR-01 final SHA not rechecked | A | Agree; also `reconcile()` auto-accepted VERIFIED with no recheck | executed regressions |
| COR-02 lease expiry reassigns live worker | B only | Agree for B; A keeps stale claims (confirmed) but trusted bare PIDs (see COR-06) | executed `test_expired_lease_of_a_live_worker_is_never_reassigned` |
| COR-03 handoff identity | A (schema gap) | Agree: `phase_id`, `worktree` unchecked; no session check; evidence ids accepted FAILED runs | executed regressions |
| COR-04 dependency types | B only | Agree for B; A already enforced kinds and cycles (re-proved) | executed `GraphAndOwnership` |
| COR-05 cross-task ownership | B only | Agree for B; A already locked scopes (re-proved) | executed `test_overlapping_scopes_cannot_be_claimed_together` |
| COR-06 PID reuse, in-process worktree lock, wrong-HEAD reuse | A | Agree on all three (lock was `threading.Lock`) | executed regressions |
| COR-07 evidence provenance | A | Agree: reuse checked log hashes but not the row itself or the command definition at acceptance | executed regressions |
| COR-08 migration chain | A and B | Agree: one schema version, no upgrade test | executed `Migrations` |
| COR-09 multi-repo contracts | A | Partly disagree: A's integration test already blocks an incompatible pair *when a check script detects it*. Agree there was no declared contract model | executed `Contracts` |
| COR-10 planner may under-classify | A | Agree for planning output; A's tier-4 task verification already ran every mandatory check | executed `test_release_plan_is_cumulative_from_the_baseline` |
| COR-11 orphan child processes | A | Agree | executed `test_crash_mid_execution_...` |

### Additional defects found during remediation (not in the audit)
| ID | Defect | Fix | Test |
|---|---|---|---|
| NEW-01 | `{"argv": ["{python}", "-c", ...]}` passed the inline-code rule (the placeholder was not normalized to `python`) | `config.command_problems` | `test_indirect_execution_routes_are_refused` |
| NEW-02 | Migration splitter assumed one statement per line; on Python 3.10 `sqlite3.Warning` escaped the rollback handler | `db._statements`, handler | `test_a_failing_migration_rolls_back` (found by running the suite on 3.10) |
| NEW-03 | Recorded approvals matched `checkpoint=''` as a wildcard for any commit | `Harness.authorized` exact match | `test_approvals_bind_to_checkpoint_and_expire` |
| NEW-04 | Evidence ids in a handoff could cite a FAILED run as long as it existed at the head | `EvidenceValidator` in `_validate` | `test_evidence_from_another_commit_or_failed_run_is_refused_in_a_handoff` |

## Corrections

| Finding | Correction (files) | Regression tests (all **executed**, passing) | Status |
|---|---|---|---|
| SEC-01 | No raw state mutation exists; owner transitions (`retry`) need a `Signer` (`core.retry`, `cli.cmd_task`) | `test_agent_cannot_approve_retry_or_trust_even_without_env_marker` | Resolved |
| SEC-02 | Trust is an RSA signature over config hash, command definitions, resolved executables and pinned script hashes (`authz.py`, `core.trust_statement/trust/trusted`); any manifest change invalidates trust | `test_trust_needs_the_owner_key_and_cannot_be_forged`, `test_editing_the_manifest_after_trust_revokes_it` | Resolved |
| SEC-03 | Executable pinning, PATH sanitizing, indirect-execution rules, git push/credential isolation, Linux netns for `network:false`, `run-command` authorization for high-risk commands (`executor.py`, `config.py`) | `CommandManifest.*`, `PublishingIsolation.*`, `test_network_false_is_enforced_where_the_kernel_allows` | **Resolved where enforceable; residual OS limits documented** (Windows/macOS network, same-user agents) |
| SEC-04 | Passphrase-sealed owner key; signed decisions bound to operation/scope/target/checkpoint/expiry/trust hash; signature verified on every use (`authz.py`, `core.decide/authorized/_approval_valid`) | `OwnerAuthorization.*` (7 tests) | Resolved against agents without the passphrase; same-OS-user tampering documented as residual |
| SEC-05 | Redacting writer for agent logs; redaction of stored handoffs, exports, packets; env-name-based secret discovery; private-key blocks | `test_an_agent_process_..._redacted`, `Secrets.*` | Resolved (pattern/value-based; residual documented) |
| SEC-06 | `hosted_ci.py` release gate, fail-closed, exact SHA, branch rules, immutable `release_checks`, bounded polling; accept() requires it for release checkpoints | `HostedGate.*` | Resolved |
| SEC-07 | Default script pinning by hash at trust; `protected-change` owner approval for protected paths | `test_a_candidate_cannot_pass_by_weakening_its_verification_script`, `test_changing_protected_files_needs_the_owner` | Resolved |
| COR-01 | Pre/post HEAD + dirty snapshot around checks; immutable `verifications` rows; acceptance and approval completion revalidate (`verification.py`, `core.verify/accept/_finish_approved`) | `ExactCheckpoint.*` (4 tests) | Resolved |
| COR-02 | (A) start-time-fenced liveness; stale claims never reassigned | `Leases.*` | Resolved |
| COR-03 | Complete typed schema; session, phase, worktree checks; evidence validated (`core._validate`) | `Handoffs.*`, `Evidence.*` | Resolved |
| COR-04 | Already correct in A; normalized `task_dependencies` table with CHECK on kinds (adopted from B) | `GraphAndOwnership.*` | Resolved |
| COR-05 | Already correct in A | `test_overlapping_scopes_cannot_be_claimed_together`, 6-process disjoint claim test | Resolved |
| COR-06 | `process_start` identity for claims, verifier and scheduler; `FileLock` (fcntl/msvcrt) around worktree creation; reuse requires reserved branch and an expected head (or descendant); otherwise quarantine | `test_a_reused_pid_...`, `test_scheduler_identity_...`, `test_a_worktree_at_a_foreign_commit_is_quarantined`, `test_disjoint_tasks_claimed_by_parallel_processes_...` | Resolved |
| COR-07 | Run digest recorded in row and event chain; `EvidenceValidator` (status, checkpoint, definition, digest, logs) used for reuse, handoffs and acceptance | `Evidence.*` | Resolved |
| COR-08 | Schema v2; backup-before-migrate; single-transaction migration with FK + integrity checks and rollback; `check_database`, `restore` | `Migrations.*` | Resolved |
| COR-09 | `contracts.py` declared contract model checked before integration verification | `Contracts.*` | Resolved |
| COR-10 | `ci.plan(release=True)` cumulative from baseline, tier 4, `omitted_reasons`, `certifies_release`; CI workflow classifies the whole PR diff | `ReleasePlan.*` | Resolved |
| COR-11 | Child pid/start recorded before waiting; leftover groups killed; orphaned groups keep the run RUNNING and block re-verification | `test_crash_mid_execution_resumes_without_false_pass_or_duplicates` | Resolved on POSIX; Windows grandchildren best-effort (documented) |

## Assignment §7 adversarial list → tests

| Scenario | Test |
|---|---|
| Simultaneous task claims | `Races.test_twenty_processes_race_for_one_task_and_exactly_one_wins` (20 OS processes) |
| Overlapping file ownership | `GraphAndOwnership.test_overlapping_scopes_cannot_be_claimed_together`, existing `Concurrency` tests |
| Worker crash holding lease | `Leases.test_expired_lease_of_a_live_worker_is_never_reassigned`, `test_a_reused_pid_...` |
| Stale worker completes reassigned task | `Handoffs.test_stale_worker_cannot_complete_a_reassigned_task` |
| Interrupted execution / shutdown recovery | `test_crash_mid_execution_resumes_without_false_pass_or_duplicates` (kill -9 equivalent `os._exit`) |
| Failed task with unrelated work | `Progress.test_a_failing_task_does_not_stop_unrelated_work` |
| SHA changes during / after verification | `ExactCheckpoint.*` |
| Corrupted evidence | `Evidence.test_tampered_log_is_not_reused`, `test_a_rewritten_run_row_invalidates_acceptance` |
| Unauthorized command manifests | `CommandManifest.*`, `test_editing_the_manifest_after_trust_revokes_it` |
| Human approval bypass | `OwnerAuthorization.*` |
| Missing mandatory CI checks | `HostedGate.*` |
| Conflicting branches and worktrees | `test_a_worktree_at_a_foreign_commit_is_quarantined`, `test_disjoint_tasks_claimed_by_parallel_processes_...` |
| Exhausted AI usage limits | `ProviderContinuation.*`, existing `test_usage_limit_preserves_work_and_a_replacement_resumes` |
| Cross-provider continuation from persisted state | `ProviderContinuation.test_claude_exhausted_then_codex_resumes_from_persisted_state_alone` |
| Unauthorized direct pushes to main | `PublishingIsolation.*` |
| Recovery without repeating valid work | `Progress.test_restart_repeats_no_valid_work` |

## Defects found by independent verification (round 1, at `3edd68b`)
The independent verifier confirmed 14 further defects (D1–D14, two HIGH) in the first remediation, several of
them weaknesses in the fixes above (SEC-03 push URL forms, SEC-07 pinning coverage, COR-01 ignored files,
COR-06 integration worktrees, COR-07 inputs-scoped reuse, SEC-06 cache/SHA handling, the review path for
COR-10's "tier 4 runs every mandatory check"). All are fixed with regression tests; see
`INDEPENDENT_VERIFICATION.md`. The "Resolved" statuses above hold only together with those fixes.
