# QA.03 evidence


| Evidence class | What was reviewed or performed | Meaning and limits |
|---|---|---|
| Independently executed | Five new focused fixtures in `qa03_repro.py`; final output `qa03-results.txt` | Each fixture asserts that a defect reproduces. `OK` means the defect was confirmed, not that the product passed acceptance. |
| Independently inspected source | Scheduler, graph, claim/lock lifecycle, recovery, worktrees, DB migration/restore, handoff validation, adapters, context packets, CLI, dashboard/reporting, discovery/converter, contracts; relevant existing tests | Supports implementation presence and control-flow conclusions; not a claim of exhaustive execution. |
| Verified existing hosted evidence | Run `52558490236`, six successful jobs; Ubuntu 3.12 job log inspected | Log reports 139 tests in 37.004 seconds, OK with two network-namespace skips. No new hosted run requested. |
| Reused prior evidence | Original audit; remediation findings/checklist/compliance matrices; independent round-1 and round-2 reports; existing regression definitions; selected final reproduction outputs | Reuse applies to the tested scenarios. It does not establish untested long-duration, cancellation, migration-edge, or resource-lock behavior. |
| Implementer rerun evidence | `verification/final-rerun/*` | These are explicitly implementer reruns, not a third independent review. Selected migration and handoff outputs inspected. |
| Unverified claims | Real Claude Code/Codex operation, real bidirectional switching, current double-click Windows experience, complete backup relocation to another machine | Prepared acceptance scenarios below; not treated as passing. |
| Environmental limits | No Windows/macOS desktop or authenticated provider execution in this workstream | Existing hosted OS results reused; no claim of local desktop/provider validation. |

Read: remediation README, reassessment instructions, SPEC_COMPLIANCE, FINDINGS_MATRIX, REMEDIATION_CHECKLIST, checklist.json, DECISION_REGISTER, EVIDENCE_LEDGER, INDEPENDENT_VERIFICATION, handoff.json, STATE, ROADMAP, ACCEPTANCE_TESTS, LIMITATIONS, and relevant operational docs. The repository reassessment instructions propose a full-suite rerun; the owner's targeted-only instructions take precedence. No complete suite or demo rerun was performed here.

Hosted provenance needs careful wording: the run metadata names head SHA `f7aaebc…`, but the inspected job log checks out `d36d430…`, the synthetic PR merge of `f7aaebc…` into `1bfad70…`. This is successful PR-integration evidence, not proof that the job executed a detached checkout of the head commit. QA.02 should reconcile any stronger exact-head claims. The current API's PR base metadata also differs from the base recorded in that historical job log; neither is evidence that this workstream modified main.

The final-rerun integration output `r1-r10_integration_worktree_adopted.out` shows the desired BLOCKED state followed by a TypeError in the reproduction's reporting code. It supports that refusal observation, not a clean passing test. Permanent regression definitions and hosted suite results provide separate evidence. This distinction is preserved rather than silently counting the output as green.


## Executed verification


Final command: `python qa03_repro.py > qa03-results.txt 2>&1`.

Five fixtures completed in 2.121 seconds on Python 3.12.16, with zero fixture errors. All five assert undesirable behavior and therefore confirm the listed defects. An initial exploratory run produced the same results; it was repeated once after restoring byte-exact snapshot content. No full-suite execution, hosted trigger, real provider invocation, benchmark rerun, or comprehensive audit was performed.

Reproduce against a disposable pinned checkout by setting `HARNESS_QA03_SOURCE` to its absolute path, then running the script. It imports the candidate's existing tests/support.py, uses throwaway test identities solely for functional project setup, creates synthetic repositories, and cleans up its disposable child. The resource fixture relies on overlapping short checks; under an unusually serialized host it may need a larger fixture sleep to expose concurrency. No product source modification is part of reproduction.

