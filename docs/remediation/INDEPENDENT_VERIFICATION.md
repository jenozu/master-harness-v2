# Independent verification

Implementation and verification were separated: verification was done by a separate agent started fresh,
with no access to the implementer's reasoning, working in its own clone at a pinned SHA, instructed to try to
break the enforced controls and to report only executed reproductions as confirmed. It modified nothing.

## Round 1 — at `3edd68b`
Full report: `verification/round1-report.md`; reproduction scripts and their outputs: `verification/round1-repro/`
(they import from the verifier's clone path `/tmp/iv`; adjust the path to re-run).

Test results reported by the verifier: 104 tests, all passing, three runs each on Python 3.13 and 3.10, no
flakes, network-namespace test executed (not skipped).

**14 confirmed defects.** The implementer re-ran every reproduction against the then-current code (all
reproduced), fixed each one, re-ran every reproduction (all now refused/blocked as expected), and added a
permanent regression test in `tests/test_verifier_findings.py`.

| ID | Sev | Defect | Fix | Regression |
|---|---|---|---|---|
| D1 | HIGH | `review: true` + no `verify` completed on review alone; tier-4 mandatory checks never ran | deterministic verification always runs before a review; reviewer claim needs `checks_passed`; reviewer approval refused without a passing verification at that head | `test_d1_review_never_replaces_mandatory_checks` |
| D2 | HIGH | files hidden by `.gitignore`/`info/exclude` were not "dirty", so the check saw files the commit lacked | ignored files (other than known caches / `security.allowed_ignored`) block verification | `test_d2_ignored_files_count_as_uncommitted` |
| D3 | MED | pinning missed `-W`/`-X` options, versioned interpreters, extension-less scripts, `-m` repo modules; pinned the wrong file for `node --require` | option-aware `script_files` with preload and `-m` handling | `test_d3_pinning_covers_options_versions_modules_preloads` |
| D4 | MED | a committed `pathlib.py` beside a pinned script replaced the stdlib import | pinned Python scripts run with `-P` (3.11+) / `-I` (3.10) | `test_d4_a_committed_module_cannot_shadow_a_pinned_scripts_imports` |
| D5 | MED | relative remote URLs (`sub/../../remote.git`) escaped the push rewrite | empty `pushInsteadOf` prefix rewrites every push URL | `test_d5_relative_push_urls_are_rewritten_too` |
| D6 | MED | `restore` accepted another project's backup bound to another key | restore checks project id and owner key against the live database by default | `test_d6_restore_refuses_another_projects_backup` |
| D7 | MED | inputs-scoped evidence reused across commits looped forever as "stale" | stale check uses `applied_to`; validator accepts a run whose evidence key equals the key at the expected checkpoint | `test_d7_inputs_scoped_reuse_across_commits_does_not_loop` |
| D8 | MED | handoff text reached task notes, events and approval reasons unredacted | redaction in `state.move`, `Store.event`, `request_approval` | `test_d8_secrets_from_a_handoff_are_redacted_everywhere` |
| D9 | MED | a commit planted in an integration worktree (`<wt>@repo`) was adopted | the harness records each integration worktree's head; any other head is quarantined | `test_d9_a_planted_commit_in_an_integration_worktree_is_quarantined` |
| D10 | LOW/MED | cached RELEASE_ELIGIBLE survived adding a required check | cache ignored when required list or source changes | `test_d10_d11_...` |
| D11 | LOW/MED | file snapshot without per-SHA keys, results without `head_sha`, or a failed status beside a successful run counted as success | results must be keyed by and report the exact SHA; any non-success status blocks | `test_d10_d11_...` |
| D12 | LOW | approval stayed valid after the configuration changed | payload trust hash must equal the current trust hash | `test_d12_an_approval_from_an_earlier_configuration_is_void` |
| D13 | LOW | scope matching ignored case on Linux | case-sensitive scope check unless Windows/macOS | `test_d13_scope_is_case_sensitive_on_case_sensitive_filesystems` |
| D14 | LOW | non-string list items raised TypeError without a recorded rejection | element type check; unexpected errors become recorded rejections | `test_d14_malformed_lists_are_recorded_rejections` |

Documentation corrected per the verifier: git push isolation is enforced for inherited-environment git but
**not** against code that rewrites its own environment (verifier repro r13 → now classified cooperative /
residual); script pinning scope stated precisely; review path, ignored files, redaction scope, approval trust
hash, restore identity and the tier-4-without-hosted-checks case documented. Previously untested controls
`isolate_home`, `network_isolation: "required"` and owner-key `rebind` now have tests.

## Round 2 — at the remediated SHA
See `verification/round2-report.md` (re-verification of D1–D14 fixes and new bypass attempts by a fresh agent).

## Self-hosting
The harness verified its own repository: `.harness/` tier-4 `REGRESSION` task run by the scheduler at
`a4876f7`, inside an enforced network namespace, verification PASSED, state COMPLETED (throwaway session
key; not an owner approval). Earlier self-hosted runs found two defects that are fixed: harness commits and
commands could use the owner's git signing key (`f614b82`), and `network: false` disabled the loopback
(`a4876f7`).

### Round 2 results (verifier at `4161dc9`; report `verification/round2-report.md`, scripts `verification/round2-repro/`)
Verifier: 122 tests pass on 3.13 and 3.10, twice each, no flakes. D1, D7, D11, D12, D13 fully fixed; nine
fixes incomplete; six new defects (NEW-1 HIGH).

| Item | Round-2 finding | Resolution | Regression test |
|---|---|---|---|
| NEW-1 HIGH | a reserved branch created before its worktree was adopted and seeded the task's base | never adopted; quarantined (agent, SCRIPT and integration worktrees) | `test_new1_...` |
| D2 (4 variants), NEW-2, NEW-4 | allowed-folder data, `.pyc`, `assume-unchanged`, `skip-worktree`; ignored check outputs blocked acceptance; runs in other checkouts were reused | **design change:** checks run in fresh detached checkouts of the exact commit; only such runs are reused or accepted; the ignored-file heuristic was removed | `test_d2_...`, `test_new2_...`, `test_new4_...` |
| D3 | `sub/../check.py`, pypy / python-dbg, deno/bun `run`, `php -d`, `--inspect-port`, `-mX`, package `__init__` | normalisation and option tables extended | `test_d3_more_shapes` |
| D4 | `-m` runner, a script argument `-m`, other-version interpreters | script-form detection; interpreter version probed (`-P`/`-I`) plus `PYTHONSAFEPATH` | `test_d4_safe_path_...` |
| NEW-3 | `-P` broke scripts importing siblings | kept on by default (secure), `"safe_path": false` opt-out per command | `test_d4_safe_path_...` |
| D5 / NEW-6 | `send-pack`, `pushurl`, fetch from the target side, bundles into local repositories | **not prevented**; documented as same-user filesystem access; remote pushes still have no credentials | — |
| D6 | identity rows removed; unbound live database | backup must carry project and owner identity matching the live key or the restoring owner's key | `test_d6_backup_without_identity_...` |
| D8 | `handoffs.reason`; truncation before redaction | body and reasons redacted before use | `test_d8_long_continuation_...` |
| D10 | swapped check, other file, rules flag served from cache | cache keyed by a fingerprint of required checks, source and rules policy | `test_d10_a_swapped_...` |
| D14 | `findings: 5`, deep nesting escaped | all list fields typed; any validation error is a recorded rejection | `test_d14_deep_...` |
| NEW-5 | capabilities inside the namespace; Unix sockets reachable | ambient capabilities cleared before exec; the verifier's sandbox ran as root, which keeps capabilities, so dropping them is **not demonstrated** here; Unix sockets documented as residual | — |
| reviewer refusal (suspected) | refused approval left no rejection row | check moved into validation: now recorded as a rejection; the reviewer's claim stays active (it can resubmit or time out) | rerun `n_reviewer_refused_state.py` |

### Final re-run by the implementer (not independent)
After the round-2 fixes, the implementer re-ran every round-1 and round-2 reproduction against the final
code; outputs are in `verification/final-rerun/`. Results:
- **Refused, blocked or failing honestly:** r01, r02, r03, r04, r04b, r05, r06, r07, r08, r09, r10, r11, r12,
  r14, r15; v_d1, v_d2 (all variants), v_d3 (table), v_d4 versioned, v_d6, v_d7/d13, v_d8, v_d9, v_d10/11,
  v_d14, n_regress_ignored_output, n_reuse_ignored_evidence, n_reviewer_refused_state.
- **Still succeed (documented residuals):** r13 (a script clears its own git isolation and pushes to a local
  repo), v_d5 push routes into local repositories, v_d3_d4 `-m chk_mod` with a planted `pathlib.py`,
  n_netns_probe Unix socket to a host service.
- **By design:** n_regress_safe_path fails with the default `safe_path: true`; it passes with
  `"safe_path": false`.

No third independent round was run. An independent reassessment should start from these files.
