# ROUND-03 evidence


Linux, Python 3.12. Seven directly relevant methods in test_final_corrections.IM02Incremental passed:

- test_qa02_f2_missing_map_never_retains_a_stale_consumer_pass
- test_qa02_f2_incomplete_map_counts_the_whole_tree
- test_qa02_f2_a_map_of_one_repository_does_not_scope_another
- test_qa02_f2_unrelated_component_and_docs_changes_still_reuse
- test_qa02_f3_inherited_temp_directories_are_part_of_the_evidence
- test_qa02_f3_temp_directory_set_by_the_command_ignores_the_inherited_one
- test_policy_versioning_invalidates_older_evidence

Two original ROUND-02 residual reproductions were retrieved from the remote audit branch and adapted to corrected expectations; both pass. Test method names retain the earlier defect descriptions for traceability, while assertions require fresh failing execution rather than cached success. Two focused additional assertions passed: command overrides reaching the actual child while retaining safe reuse, and a stored policy-v2 pass requiring execution at policy v3. Total: **11 targeted test methods passed** (including parameterized subcases).

Reproductions are in reproductions/. Run each from the pinned implementation repository root with Python; they use tests/support.py and disposable local synthetic repositories. No providers or services involved. Logs are preserved with this report. Seven regression methods can be selected with PYTHONPATH=tests python -m unittest followed by the fully qualified names above and -v.

## Benchmark

| Scenario | Selected | Executed | Reused | Verification-call seconds |
|---|---:|---:|---:|---:|
| Valid component map, supplied benchmark | 36 | 11 | 25 | 7.22 |
| Same changed-tree scenario without map | 36 | 36 | 0 | 19.26 |

Both match reported counts. The unmapped variant changes only the benchmark component-map setting and local import-root resolution; it preserves all six tasks, checks and changes. The published runner resolves its repository root from the current working directory for portability. Both runs finished all six tasks. Timing excludes checkout preparation and wider orchestration. No measured token/cost or generalized speedup claim. Correct fallback sacrifices reuse when impact cannot be established, while mapped independence retains reuse.


## Prior evidence effects
 QA.01 / QA.03 acceptance evidence

Only executor evidence identity/classification and incremental explanations changed in application code since the previous checkpoint. Core acceptance/approval handling, hosted gate logic, authentication, scheduler, cancellation, resource reservations, migrations and graph implementations did not change in this diff. No weakening of those controls was observed in the limited diff; their broader behavior was not rerun or recertified.

**Coordinator review required:** all earlier policy-v2 cached execution evidence is incompatible with v3 and must not be treated as reusable acceptance evidence for the new checkpoint. Stored task-verification records that cite old keys may need fresh verification through existing acceptance revalidation. More conservative reruns can lengthen task verification and resource occupancy; earlier timing/efficiency evidence does not establish new operational timing. Previously accepted source-level QA.01/QA.03 conclusions are not automatically revoked, but exact-checkpoint test/hosted evidence cannot be carried forward as new-SHA acceptance without the coordinator's dependency-aware disposition. No authorization to broaden verification was needed or exercised.

The implementation handoff's specific im02_r2 block and correction register accurately describe this scoped change; older generic fields summarize previous rounds and are not treated as fresh execution evidence.

## Evidence provenance and limits

Independent execution: regressions.log, residuals.log, effective-policy.log, benchmark-mapped.json, benchmark-unmapped.json.
Independent source inspection: exact pinned limited diff and the implementation documentation described above.
Reused: ROUND-02 residual setup, unaffected prior workstream evidence and prior assessment history; implementation benchmark counts used only as comparison claims, independently checked here.
Unperformed: full suite, actual JavaScript/TypeScript compilation, local Windows/macOS runtime execution, real providers, new hosted CI inspection, unrelated findings, cryptographic assessment. No claim of hosted success at this SHA.

Original weighted rubric values are historical only; no new whole-project or whole-category score assigned by this two-finding verification. Owner acceptance and the coordinator's final release reconciliation remain outstanding.

## Handoff

Close QA02-F2/F3 for this checkpoint and approved scope. Keep N1 non-blocking. Reconcile the v3 evidence invalidation with QA.01 acceptance and QA.03 operational evidence. No further correction requested by QA.02 ROUND-03. Stop after publication; no merge or owner acceptance.
