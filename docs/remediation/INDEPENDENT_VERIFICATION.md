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
