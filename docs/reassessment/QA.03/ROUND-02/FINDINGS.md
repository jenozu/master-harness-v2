# Findings and dispositions

| Finding | Status | Independent evidence |
|---|---|---|
| QA03-F01 | VERIFIED_RESOLVED | IM03Scheduler long-worker test exceeds 500 accelerated observations, completes A and downstream B in one start; explicit wall-time budget and livelock tests pass. Waiting on live sessions no longer consumes the old iteration cap. |
| QA03-F02 | VERIFIED_RESOLVED | IM04Resources: same resource serialization, distinct-resource overlap, contention deferral without attempt consumption, tier-widened reservations and direct check reservations all pass. Source uses transactional schema-v3 reservations with token/PID identity and finally release. |
| QA03-F03 | VERIFIED_RESOLVED | IM03Scheduler actual local ProcessAdapter child is stopped and reaped before paused return; resume completes. Unconfirmed termination retains stale claim. Source processes cancel before paused exit. |
| QA03-F04 | VERIFIED_RESOLVED | IM05 migration preserves completed/cancelled/missing prerequisite IDs as blocking HUMAN placeholders, reports each and preserves open subtasks. Dependents do not dispatch before resolution; synthetic owner resolution then permits completion. Updated V1 conversion regression passes. |
| QA03-F05 | VERIFIED_RESOLVED | IM05 rejects phase self-cycle, cycle through empty phase and duplicate phase IDs; verifies transitive ordering through empty phase. Existing Scheduling tests cover task cycle, missing dependency, typed states and ordinary phase ordering. |


## Residual observation
 within the corrected scheduler
`_state_signature` constructs `tuple(r)` from dictionary rows, so those tuple elements are column names rather than row values. Row counts plus run/handoff counts still change, and the executed long-worker/downstream and livelock scenarios pass. This is a **source-inspected, non-blocking improvement QA03-R2-N01**, not an independently reproduced new release failure: use explicit value tuples for the selected fields so the no-progress safeguard accurately detects state-only transitions. A focused regression should compare signatures before and after such a transition. No extra test or investigation was started for this observation. It does not reopen the removed 500-idle-observation cutoff.

