# Evidence

Command in the pinned source snapshot:
`PYTHONPATH=tests python -m unittest -v test_final_corrections.IM03Scheduler test_final_corrections.IM04Resources test_final_corrections.IM05MigrationAndGraph test_migration_v1 test_scheduling`

**20 tests, 9.245 seconds, OK, no skips reported.** Output preserved in reproductions/results.txt. Linux/Python 3.12; installed cryptography 50.0.0 used only as the current functional dependency, not reviewed or tested cryptanalytically. No dependency installation performed.

The correction tests adapt the earlier synthetic defect reproductions to require corrected behavior. Published QA.03-only extraction preserves their test bodies and excludes the other assignments' tests. It was not rerun after extraction; the execution claim applies to the pinned upstream classes listed in the command. Long-duration behavior is simulated with accelerated local sleeps and a mock provider; it is not a real several-minute Claude/Codex trial. Cancellation uses a real local subprocess but does not establish Windows descendant termination.

## Existing CI checked once
Run 52605962433 reported head SHA 46401cfe21fbf53d2bcc75d903c04f2a755a6937, **queued**, conclusion null at the single read. No polling, waiting or manual trigger occurred. Earlier successful runs are historical evidence only. A coordinator must verify the final hosted outcome before release acceptance; this workstream PASS does not assert green CI.


## Scope and reused evidence

Reused previous published evidence for unaffected claims/fencing/worktrees/handoff/persistence behavior. Reused implementer correction documentation as navigation, not independent proof. Independently inspected the actual affected code and executed only the named correction classes and their immediate scheduling/migration dependencies. Did not rerun the full suite, demo, benchmark, security tests, efficiency tests, provider trials or desktop acceptance. No optional broad review round undertaken.

Original weighted rubric remains historical, not rescored by this correction-only assignment: Architecture 8.0 (15%), Persistence 8.0 (15%), Autonomous orchestration 6.0 (15%), Concurrency 6.5 (10%), Specification 6.5 (10%), Usability 7.5 (5%); historical applicable subtotal 49.75/70. Those values describe ROUND-01, not a newly calculated release score. Security and verification rubric categories remain with QA.01/02.

