# IM.08 handoff: verification evidence integrity correction

**Status:** published to `build/v2` (PR #1). Hosted CI pending at the time of writing. Owner Windows retest not yet
run. Not accepted, not merged.

**Implementation checkpoint:** `2275126d0cfc421b0ed5c576d2ec69bd9a170ec4` (previous release checkpoint
`ce4741de93964818259e74bcf9514fa051587041`). Later commits on the branch change documentation only.

**Hosted CI:** <https://github.com/jenozu/master-harness-v2/pull/1/checks>. The exact run URL is in the PR
description.

## Confirmed root cause
Two separate defects. Both reproduced on a synthetic copy of the trial before the fix.

1. **This explains the Windows observation.** `checks plan GREET` evaluated GREET's accepted candidate in its
   task worktree, while `checks run` tests the repository's own checkout. The harness does not merge task
   branches, so `main` can still hold the stub. Neither output named the commit, and `status` said 2/2 accepted
   with no hint that this says nothing about `main`. The synthetic run showed the same pattern: run-000002
   PASSED on the candidate, run-000003 FAILED on `main`, plan still reusing run-000002.
2. **Independent defect, also confirmed.** `Executor.reusable()` searched only PASSED runs, so a newer failure
   with the *same* evidence key did not stop an older pass from being reused or from supporting acceptance.

Ruled out: a committed source change did invalidate evidence (its new regression test passes on the old code).

**Inferred, not observed:** that on your machine `4d475d52` is GREET's candidate and `8d307c8d` is `main`. The
trial has no declared `inputs`, so the whole tree is in the key, and a pass and a failure of this check can only
share a key if the check is non-deterministic. Confirm with the read-only commands under "Confirm the diagnosis".

## What changed
| File | Change |
|---|---|
| `harness/executor.py` | A newer clean FAILED or TIMEOUT run on the same inputs withdraws an older pass. Runs record a scope-independent `inputs_key`, so this also works between exact-commit and scoped evidence |
| `harness/verification.py` | Superseded runs no longer validate acceptance or handoff evidence |
| `harness/ci.py` | `ci plan` uses the same rule |
| `harness/incremental.py` | The plan shows "run" for newer failures, uncommitted changes and `modifies_files`; completed tasks are planned against the current checkout; lists accepted tasks not proven for it |
| `harness/cli.py`, `report.py`, `dashboard.py` | Name the evaluated commit; flag accepted tasks that are not verified for the current checkout |
| `tests/test_evidence_supersession.py` | Seven regression tests |
| `docs/CI_OPTIMIZATION.md`, `docs/STATE.md`, this file | Documentation |

Unchanged: evidence key policy (v3, so earlier evidence stays comparable), database schema, trust record, security
and release gates, dependencies. Nothing rewrites or deletes an evidence record.

## Regression tests and results
| Required case | Test (`test_evidence_supersession.py`) |
|---|---|
| Pass, then a committed change that fails | `committed_change_that_breaks_the_check_invalidates_the_pass` |
| Pass, then a newer failure on equivalent inputs | `newer_failure_on_the_same_inputs_supersedes...`, `failure_in_one_evidence_scope...`, `which_outcomes_withdraw_a_pass` |
| Replanning after a failure | `newer_failure_on_the_same_inputs_supersedes...` |
| Correction, then a fresh pass | same test, and `pending_acceptance_is_re_verified...` |
| Safe reuse of unchanged evidence | same test (unrelated check), `uncommitted_changes...` |
| Accepted task whose evidence no longer applies | `accepted_task_is_not_reported_as_verified...` |

Results on Linux, code identical to `2275126d`:
- Full suite, Python 3.13: 196 tests, OK.
- `test_evidence_supersession.py` (7) and `test_incremental.py` (8), Python 3.10: OK.
- New tests against the old harness code: 6 of 7 fail; the committed-change test passes.
- Windows: **not run locally.** The hosted `test (windows-latest, 3.12)` job covers it.

## Remaining limitations
- `checks run` never creates reusable evidence and `checks verify` refuses a completed task. A completed task
  stays listed as not verified until the checkout matches verified inputs again, or a new task (for example a
  SCRIPT task, which needs `trust` again) verifies the newer commit.
- Without a component map, any committed change makes whole-tree evidence stop applying, so `status` can list
  CHECK as well as GREET.
- Failures on uncommitted changes, infrastructure errors, cancellations and interruptions do not withdraw a pass.
- The environment is part of the key: a failure recorded with a different `PATH`, `TEMP` or Python does not count
  against a pass recorded under the original one.
- `status` and the dashboard now compute evidence keys, so they are slower on large repositories (not measured).

## Windows: update and retest (Command Prompt)
Nothing here deletes or rewrites evidence. The one command that adds a record is marked.

```bat
cd /d C:\harness\master-harness-v2
.venv\Scripts\activate.bat
git status --short
git fetch origin
git checkout build/v2
git pull --ff-only origin build/v2
git rev-parse HEAD
```
`git rev-parse HEAD` must print the "Final SHA" in the PR description. The install is editable, so no reinstall is
needed. If `git status --short` lists changes, stop and keep them.

### Confirm the diagnosis (read-only)
```bat
git -C C:\harness\trial rev-parse HEAD
harness.bat task show GREET -C C:\harness\trial
harness.bat evidence show run-000002 -C C:\harness\trial
harness.bat evidence show run-000003 -C C:\harness\trial
```
Expected: `head_sha` of GREET and the checkpoint of run-000002 start `4d475d52`; `HEAD` and the checkpoint of
run-000003 start `8d307c8d`. If not, send this output before going on.

### Corrected behaviour (read-only)
```bat
harness.bat status -C C:\harness\trial
harness.bat checks plan GREET -C C:\harness\trial
```
Expected: `status` still says 2/2 accepted and adds a note naming GREET (and possibly CHECK) as not verified for
the current checkout. The plan says `"checkout": "current repository checkout"`, `"to_reuse": 0`, `"to_run": 1`,
and `"in_current_checkout": false` if you never merged the candidate. With the same Command Prompt setup as the
original run, the first reason names run-000003 as FAILED.

### Failure is remembered (adds one run record)
```bat
harness.bat checks run check-greet -C C:\harness\trial
harness.bat checks plan GREET -C C:\harness\trial
```
Expected: `tested current checkout: main@8d307c8d...`, `check-greet: FAILED`, and the plan still says "run",
naming the new run. `checks verify GREET` still refuses, because GREET is completed.
