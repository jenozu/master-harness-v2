# Verification evidence (bounded final remediation)

Policy: reuse the reassessments' reproductions, run directly affected tests per package, one comprehensive
local run after integration, one hosted CI run at the final SHA. No independent audit rounds were started.

## Reused (not re-executed)
| Evidence | Source | Used for |
|---|---|---|
| QA.01 reproductions `targeted_checks.py`, `cache_check.py` | `audit/qa-01-security` | converted into IM.01 tests (expectations inverted) |
| QA.02 reproductions `qa02_adversarial.py`, `qa02_env.py`, `qa02_task_false_pass.py` | `audit/qa-02-efficiency` | converted into IM.02 tests |
| QA.03 reproductions `qa03_repro.py` (5 cases) | `audit/qa-03-orchestration` | converted into IM.03/IM.04/IM.05 tests |
| Reassessment findings, reports, handoffs | all three branches | not re-audited; findings taken as confirmed |
| Earlier remediation evidence (`../EVIDENCE_LEDGER.md`, `../verification/`) | `build/v2` | unchanged areas: owner signatures, migrations, handoff fencing, worktree quarantine, redaction |

## Executed in this assignment (local, Linux, Python 3.13)
| Step | Scope (tier) | Tests | Result |
|---|---|---|---|
| IM.01 directly affected | T1/T2: OwnerAuthorization, HostedGate, ExactCheckpoint, verifier findings r1/r2 | 39 | pass |
| IM.01 regressions | T1 | 7 | pass |
| IM.02 directly affected | T1/T2: test_incremental, test_execution, Evidence, verifier r1/r2 | (modules) | pass |
| IM.02 regressions | T1 | 10 | pass |
| IM.03 regressions | T1 | 5 | pass (after one keyword fix in the new code) |
| IM.04 regressions | T1 | 5 | pass |
| IM.05 regressions + `test_migration_v1` | T1 | 4 | pass (after correcting one test fixture) |
| **Comprehensive run after integration** (authorized once) | T4 | 169 | 168 pass, 1 fail: `test_lockfile_change_invalidates_previous_evidence` asserted the QA02-F5 defect; test updated (see register) |
| Re-run of that one module only (test-only change; other 168 results unaffected) | T1 | `test_ci_multirepo_cli` | pass |
| Incremental benchmark (measurement) | — | `benchmarks/incremental.py` | see below |

No second comprehensive local run was made: the only change after it was a test file, which cannot alter
the other modules' results.

## Incremental verification measurements (measured; synthetic project; no token/cost figures)
`python benchmarks/incremental.py` (six components, one changed per iteration, 0.4 s per check), under the new
key policy v2:

| Iteration | Selected | Executed | Reused | Seconds | Invalidated (reason) |
|---|---|---|---|---|---|
| T0 | 6 | 6 | 0 | 3.03 | — (no earlier evidence) |
| T1 | 6 | 1 | 5 | 0.56 | billing: relevant content changed: billing/mod.py |
| T2 | 6 | 1 | 5 | 0.60 | search: relevant content changed: search/mod.py |
| T3 | 6 | 1 | 5 | 0.60 | ui: relevant content changed: ui/mod.py |
| T4 | 6 | 1 | 5 | 0.57 | api: relevant content changed: api/mod.py |
| T5 | 6 | 1 | 5 | 0.60 | jobs: relevant content changed: jobs/mod.py |
| **Total** | 36 | 11 | 25 | 5.96 | — |

Same reuse as before the correctness fixes (25 of 36), so tightening the key did not disable incremental
verification. Seconds are verification-call wall time only: they exclude verification-checkout creation and
wider orchestration, and are not end-to-end resource consumption (QA02-N1).

What the stricter key now invalidates that it previously reused (each demonstrated by a test): transitive
component dependencies, unmapped files, shared build/test configuration, inherited environment (e.g. `LANG`),
executable and toolchain binaries, file mode changes, older key policies.

## Deferred
- Windows/macOS execution of the new scheduler cancellation tests: run by hosted CI (see `HANDOFF.json`);
  Windows descendant-process termination remains best effort and is not claimed.
- Real-provider (Claude Code, Codex) long-running workers: not run (owner gate O-04).
- IM.06, IM.07: deferred during IM.01–IM.05; later decided (D.01 implemented, D.02 documented), see the last section.
- Independent correction-specific verification: arranged by the coordinator.

## Hosted CI
| Run | SHA | Result | Action |
|---|---|---|---|
| 52596490080 | `b146baa` | ubuntu 3.12 ✅, ubuntu 3.10 ✅, **windows 3.12 ❌** (1 of 169: `test_qa03_f01_long_running_worker…`: 300 waits, expected > 500), macOS queued | test defect: the fixture adapter counted *status calls*, which differ per platform, instead of scheduler waits; fixed to count waits (assertion unchanged); IM.03 module re-run locally |
| 52598307778 | `f43fc67` | ubuntu 3.12 ✅, ubuntu 3.10 ✅, the IM.03 fix ✅ on Windows, **windows 3.12 ❌** (1 of 169: `test_distinct_resources_still_run_in_parallel`, which had passed on Windows in run 52596490080), macOS queued | timing-flaky test: it asserted wall-clock overlap of two 0.7 s sleeps; a slow runner can start the second process later than that. Replaced by a deterministic rendezvous (each check waits for the other's start marker). Code unchanged |
| 52600138823 | `2288764` | ubuntu 3.12 ✅, ubuntu 3.10 ✅, **windows 3.12 ✅**, `changes` ✅; macOS 3.12 still in progress at the single permitted check (2026-12-29 ~15:00 local); `required` pending | IM.01–IM.05 green on every platform that reported. The owner checks macOS |
| 52600138823 (final result) | `2288764` | all six checks ✅ including macOS and `required` (checked 2026-12-29 ~15:10) | — |
| 52602086307 | `6ee87b8` | ubuntu 3.12 ✅, windows 3.12 ✅, **ubuntu 3.10 ❌** (4 CLI tests: `SyntaxError: f-string: unmatched '('` at `harness/cli.py:60`, nested double quotes inside an f-string are valid only on Python 3.12+), macOS cancelled, `required` ❌ (correctly) | regression introduced by D.01's CLI change. Fixed by computing the path before the f-string. Every tracked `.py` file now compiles under Python 3.10.20, and the CLI and owner tests passed on 3.10 (30 tests, OK). The full suite was not re-run |
| next | the fix commit | see PR #1 description | justified by the failure above |

Each additional hosted run is justified by the failure in the row above it; no run was made without one.

## Owner decisions D.01 / D.02 (2026-12-29, 14:55)
- **Executed, focused:** `test_owner_crypto` (11 new tests) and the authz-dependent modules (`test_verifier_findings`,
  `test_adversarial_security`, `test_ci_multirepo_cli`, `test_verifier_round2`): 70 tests. One expectation was tied
  to format 1 (`test_owner_key_file_is_sealed` tampered with the old `ciphertext` field). It was rewritten to
  tamper with the encrypted PKCS#8 body instead, and a swapped-public-key case was added, so the property is
  kept and strengthened.
- **Executed, comprehensive (one run, justified):** every trusted-project test depends on the signing module,
  and a new runtime dependency is a mandatory release change. Result: `python -m unittest discover -s tests`
  ran 180 tests in 61.7 s, **OK** (Linux, Python 3.13, cryptography 50.0.1).
- **Not executed:** no hosted re-run was requested; the final push triggers one, which was checked once.

## IM.02-R2 (residual QA02-F2/F3)
Local, Linux. Only directly affected tests and the existing benchmark; no full suite, no new audit.

| Step | Result |
|---|---|
| `IM02Incremental`, `IM01Acceptance.test_qa02_f4_*`, `test_incremental`, `test_execution` after the fix, before fixture updates (34 tests) | 3 failures, all tests that expected reuse with no component map; maps added |
| Same plus `test_adversarial_integrity.Evidence` and the D7 reuse test (38 tests, Python 3.13) | OK |
| `IM02Incremental`, `test_ci_multirepo_cli`, `test_adversarial_recovery`, `test_recovery_security`, `test_verifier_round2`, `ReleasePlan` (57 tests, Python 3.13) | OK |
| `IM02Incremental`, `test_incremental`, `test_execution` on Python 3.10.20 (33 tests) | OK |
| Benchmark as it was (no component map) | 36 selected, 36 executed, 0 reused, 17.6 s |
| Benchmark with its component map (`benchmark-incremental-im02-r2.json`) | 36 selected, 11 executed, 25 reused, 5.83 s |

Hosted CI: one run on the pushed commit; its URL is in the PR #1 description.
