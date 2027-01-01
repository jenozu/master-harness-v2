# Release preparation evidence (REL.01)

Implementation checkpoint: `caf4c3588a6b49e54af25949c875b63c2bc14b4a` (parent: reviewed checkpoint
`06679b7e783110e61f4ea65e2ddbaf8d6758497e`). `git diff 06679b7 caf4c35 -- harness pyproject.toml` is empty: no
application or dependency change.

## Executed now, at the implementation checkpoint, clean tree, Linux
| Selection | Tests | 3.13 | 3.10 |
|---|---|---|---|
| `test_release_gate.py` (new) | 5 | OK | OK |
| `test_final_corrections.py` (acceptance, evidence policy v3, scheduler, resources) | 34 | OK | OK |
| `test_incremental.py` | 8 | OK | OK |
| `test_execution.py` | 11 | OK | OK |
| `test_concurrency.py` | 9 | OK | OK |
| `test_adversarial_security.py -k HostedGate` | 3 | OK | OK |

Logs: `evidence/focused-py313.log`, `evidence/focused-py310.log` (70 tests each, no skips).

- The new gate tests were also run against the previous workflow: 2 of 5 failed, as they should.
- Gate script truth table: of 75 input combinations only (success, code=true, test=success) and
  (success, code=false, test=skipped) pass.
- **Full suite: not run locally.** The workflow change escalates under `AGENTS.md`; the hosted matrix on the
  pushed head is what satisfies it.
- **Windows walkthrough rehearsal** (Linux, throwaway project, throwaway test key via the library in place of the
  interactive `trust`): validate, start, resume, reuse, claim, release, second claim with uncommitted work kept,
  complete, 2/2 accepted. Not a Windows run and not a real-provider run.

## Reconciliation with earlier QA evidence
| Source | Ran at | Status now |
|---|---|---|
| QA.01 ROUND-02 PASS (`dd72833`) | `46401cf` | Historical. `executor.py`/`incremental.py` changed afterwards, so it is not exact-SHA acceptance. Acceptance and hosted-gate behaviour re-run above (not QA.01's own 25 checks) |
| QA.03 ROUND-02 PASS (`8b90ea9`) | `46401cf` | Historical; its timing (20 tests, 9.245 s) is not carried. Scheduler and resource behaviour re-run above. Nonblocking QA03-R2-N01 stays open |
| QA.02 ROUND-03 PASS (`025d059`) | `06679b7` | Findings apply to unchanged `harness/`; its tests and benchmarks were not re-run by QA.02 here. Nonblocking QA02-N1 stays open |
| QA.04 CONDITIONAL (`3755259`) | review of `06679b7` | This work answers its four corrections |
| Hosted run 52611214776 | `06679b7` | Historical: Linux and Windows green, macOS cancelled, `required` failed |

**Policy v3:** cached results keyed under policy v2 are refused
(`test_policy_versioning_invalidates_older_evidence`, run above). No stored harness evidence was migrated or
reused; every result in the table above was newly executed.

QA reports remain on their audit branches, unchanged.
