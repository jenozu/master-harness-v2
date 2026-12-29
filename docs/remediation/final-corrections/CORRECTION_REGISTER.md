# Correction register (bounded final remediation)

Inputs, read directly from their branches (not merged): QA.01 `audit/qa-01-security` @ `6d708c7` (PR #5),
QA.02 `audit/qa-02-efficiency` @ `ec11932` (PR #4), QA.03 `audit/qa-03-orchestration` @ `ca2599e` (PR #3).
Implementation checkpoint before this work: `build/v2` @ `f7aaebc` (verified remote). Finding IDs are the
reassessments' own.

Status: ✅ corrected and regression-tested · 📄 documentation corrected · 🔒 owner decision pending (none remain) ·
🗂 backlog (non-blocking).

| Finding | Severity / class | Package | Source files changed | Regression tests (`tests/test_final_corrections.py` unless noted) | Acceptance criterion | Status |
|---|---|---|---|---|---|---|
| QA01-01 expired earlier approval completes | HIGH, release-blocking | IM.01 | `core.py` (`acceptance`, `finalize`, `_finish_approved`, `reconcile`) | `test_qa01_01_expired_earlier_approval_blocks_the_final_decision` | every completion path re-checks every configured, protected-change and dynamically requested approval through `authorized()` (expiry, denial, exact checkpoint); expired decisions are re-requested | ✅ |
| QA01-02 approval completion omits hosted gate; success cache never expires | HIGH, release-blocking | IM.01 | `core.py` (`acceptance`), `hosted_ci.py` (`gate`) | `test_qa01_02a_…`, `test_qa01_02b_…`, `test_qa01_02c_…` | hosted gate re-applied at every completion, including after the final owner decision; every cached verdict (success included) is fresh for at most `poll_seconds`; changed or unknown rules after green block | ✅ |
| QA01-03 no configured controller/worker isolation | HIGH, deployment prerequisite | IM.07 | — (docs only: `SECURITY_MODEL.md` release restriction) | — | D.02 approved: V2.0 restricted release; restrictions, safe deployment, limitations and the V2.1 isolation roadmap in `docs/RELEASE_V2_0_RESTRICTIONS.md`; isolation deferred to V2.1 by decision | 📄 documented (accepted limitation) |
| QA01-04 custom cryptography | MEDIUM, mandatory design correction | IM.06 | `harness/authz.py`, `cli.py`, `db.py`, `pyproject.toml`, CI | `tests/test_owner_crypto.py` (11), `OwnerAuthorization` | D.01 approved: Ed25519/PKCS#8 via `cryptography`; format 1 limited to handover | ✅ corrected |
| QA01-05 approval docs overstate signed/enforced fields | LOW, non-blocking | (doc) | `docs/APPROVAL_POLICY.md` | — | docs state that reason is not signed and restrictions are owner-facing, not enforced | 📄 |
| QA02-F1 dependents' evidence not invalidated | HIGH, release-blocking | IM.02 | `executor.py` (`key_parts`, `dependency_closure`, `relevant`, `KEY_POLICY=2`) | `test_qa02_f1_transitive_dependents_are_invalidated`, `test_qa02_task_level_false_pass_is_gone` | reuse-enabled outcomes equal forced outcomes along a dependency chain | ✅ |
| QA02-F2 conservative escalation collapses into reuse | HIGH, release-blocking | IM.02 | `executor.py` (`relevant`, `CONFIG_FILES`) | `test_qa02_f2_uncertain_and_shared_configuration_invalidates`, `test_qa02_f2_config_files_count_without_a_component_map`, `test_qa02_f2_unrelated_component_and_docs_changes_still_reuse` | unmapped and shared-configuration changes invalidate scoped evidence; provably unrelated components and docs still reuse | ✅ |
| QA02-F3 environment wider than fingerprint | HIGH, release-blocking | IM.02 | `executor.py` (`environment_identity`, `_file_identity`), `config.py` (`toolchain`) | `test_qa02_f3_inherited_locale_is_part_of_the_evidence`, `test_qa02_f3_toolchain_program_identity_and_unverifiable_tools` | inherited variables, command/passthrough env, isolation policy, executable and declared toolchain binaries are in the key; an unverifiable toolchain is never reused | ✅ |
| QA02-F4 `release: true` skips mandatory local escalation | HIGH, release-blocking | IM.01 | `config.py` (task normalisation) | `test_qa02_f4_release_tasks_run_every_mandatory_local_check`, `test_qa02_f4_release_with_a_lower_tier_is_rejected` | release tasks are tier 4 (incompatible tier rejected) | ✅ |
| QA02-F5 planner/packet overstate evidence | MEDIUM, mandatory spec deficiency | IM.02 | `ci.py` (`plan` uses the validated `reusable`) | `test_qa02_f5_planner_and_packet_never_call_unvalidated_runs_applicable`; updated `test_ci_multirepo_cli.test_lockfile_change_invalidates_previous_evidence` | only validated evidence is labelled applicable; candidates are labelled unvalidated in plan and reassessment packet | ✅ |
| QA02-N1 docs/measurement precision; mode/type | non-blocking (mode/type: key-hardening review) | IM.02 (mode) / doc | `gitops.tracked(with_mode)`, `CI_OPTIMIZATION.md` | `test_file_mode_changes_invalidate_scoped_evidence`, `test_policy_versioning_invalidates_older_evidence` | file mode/type in scoped keys; older keys versioned out; benchmark caveats stated | ✅ / 📄 |
| QA03-F01 scheduler stops after 500 cycles with live workers | HIGH, release-blocking | IM.03 | `scheduler.py` (`run`, `_state_signature`, `_budget`), `cli.py` (`--max-seconds`) | `test_qa03_f01_long_running_worker_then_downstream_without_a_second_start`, `test_wall_time_budget_is_explicit_and_keeps_claims`, `test_livelock_protection_still_stops_eventful_cycles_without_state_change` | live-worker waiting is not cycle-limited; livelock limit counts only cycles without state change; an explicit budget stop is reported and keeps claims | ✅ |
| QA03-F02 command resources not locked during AGENT verification | HIGH, release-blocking | IM.04 | `core.py` (`reserve`, `run_checks`, `verify`, `ResourceBusy`), `db.py` (schema v3) | `IM04Resources` (5 tests) | same resource serialised, distinct resources overlap, contention defers without spending an attempt, widened checks reserved for their run, direct `checks run` reserves | ✅ |
| QA03-F03 pause with cancellation leaves worker alive | HIGH, release-blocking | IM.03 | `scheduler.py` (`cancel_all` before pause exit), `adapters.py` (`wait_stopped`) | `test_qa03_f03_pause_with_cancel_stops_and_reaps_the_worker`, `test_qa03_f03_unconfirmed_termination_keeps_the_claim` | cancellation handled before pause; worker stopped and reaped; unconfirmed termination keeps the claim | ✅ (POSIX executed; Windows descendants best effort, documented) |
| QA03-F04 V1 converter drops prerequisites | HIGH, release-blocking for migration | IM.05 | `discover.py` (`plan_from_v1`) | `test_qa03_f04_done_cancelled_and_missing_prerequisites_block_dependents`; updated `test_migration_v1` | done, cancelled and missing prerequisites become blocking HUMAN placeholders with the same id; listed separately; dependents never dispatch before resolution | ✅ |
| QA03-F05 phase cycles through empty phases | MEDIUM, mandatory spec deficiency | IM.05 | `graph.py` (`validate_graph`, `edges`), `config.py` (duplicate phase ids) | `test_qa03_f05_phase_cycle_through_an_empty_phase_is_rejected`, `test_qa03_f05_ordering_passes_through_an_empty_phase` | phase DAG validated independently (self-cycles, empty-phase cycles, duplicates); ordering is transitive through empty phases | ✅ |

## IM.02-R2: residual corrections after QA.02 ROUND-02 (2026-12-29)
Input: `audit/qa-02-efficiency` @ `f8e9dd5`, `docs/reassessment/QA.02/ROUND-02/`, audited at `46401cf`.
The IM.02 rows above for F2 and F3 were only partially resolved; these rows complete them.

| Finding | Source files changed | Regression tests | Acceptance criterion | Status |
|---|---|---|---|---|
| QA02-F2 missing/incomplete map allows stale reuse | `executor.py` (`map_uncertain`, `repo_components`, `relevant`, `scope`, `KEY_POLICY=3`), `incremental.py` | `test_qa02_f2_missing_map_never_retains_a_stale_consumer_pass`, `…_incomplete_map_counts_the_whole_tree`, `…_a_map_of_one_repository_does_not_scope_another`; kept: `…_unrelated_component_and_docs_changes_still_reuse` | uncertain dependency impact counts the whole tree; mapped unaffected components still reuse | ✅ corrected, awaiting verification |
| QA02-F3 temp-directory variables not fingerprinted | `executor.py` (`environment_identity`) | `test_qa02_f3_inherited_temp_directories_are_part_of_the_evidence`, `…_temp_directory_set_by_the_command_ignores_the_inherited_one` | a changed effective `TEMP`/`TMP`/`TMPDIR` invalidates; an identical one reuses | ✅ corrected, awaiting verification |

**Behaviour change:** a project with no component map no longer reuses scoped evidence across changed trees.
`test_qa02_f2_config_files_count_without_a_component_map`, which expected that reuse, was replaced. Three older
tests and the benchmark now declare a component map; their assertions are unchanged.

QA02-N1: the benchmark link is now a clickable relative link. The caveat on interrupted and retried attempt
metrics remains open (non-blocking).

## Dependencies between packages
IM.01 uses IM.02's evidence (revalidation) unchanged in interface; IM.04's reservation wraps `run_checks`,
which IM.02's metrics measure; IM.03 and IM.05 are independent. Changes were batched into one implementation
commit; the single comprehensive run happened after integration.

## Test changes that are not new regressions
- `test_migration_v1`: previously asserted the dependency deletion QA03-F04 identified; now asserts the
  placeholder (stronger).
- `test_ci_multirepo_cli.test_lockfile_change_invalidates_previous_evidence`: previously asserted that a run
  outside a harness checkout "still applies" (the QA02-F5 defect); now uses validated evidence and asserts
  the validated label. The unvalidated case is covered by the QA02-F5 regression.
