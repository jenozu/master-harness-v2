# Independent verification: Master Harness V2 @ 3edd68bcc6c3b2af889c3c27d3cc624d4efeadb0

## Environment and commands run

- I cloned `/home/claude/master-harness-v2` to `/tmp/iv` and checked out `3edd68bcc6c3b2af889c3c27d3cc624d4efeadb0`. I modified nothing in either repository. `git status` in `/tmp/iv` is clean.
- Note: the source clone has moved on since that commit. It is now at `a4876f7` (two more commits: `f614b82`, `a4876f7`) and has uncommitted edits to `docs/ACCEPTANCE_TESTS.md`, `harness/authz.py`, `harness/cli.py`, `harness/util.py` and `tests/test_adversarial_security.py`, plus an untracked `docs/remediation/REASSESSMENT_INSTRUCTIONS.md`. I did not make those changes. **Everything below applies to 3edd68b only.**
- Interpreters: Python 3.13.18 (`python3`) and Python 3.10 (`/root/.local/share/uv/python/cpython-3.10-linux-x86_64-gnu/bin/python3.10`). Linux. Unprivileged network namespaces are available (`unshare --net --map-current-user`), so the netns test really runs and is not skipped.
- Suite: `python3 -m unittest discover -s tests` and the same with the 3.10 interpreter, three times each. Run 3 ran both interpreters at the same time to stress concurrency.
- Reproductions are in `/tmp/repro/`. Shared helper: `/tmp/repro/common.py`, which imports `tests/support.py` from `/tmp/iv`. Each `rNN_*.py` saved its output next to it as `rNN.out`. Run one with `cd /tmp/repro && python3 rNN_*.py`.
- No network, paid APIs or AI CLIs were used.

## Test results

| Run | Interpreter | Result |
|---|---|---|
| 1 | 3.13 | Ran 104 tests in 69.2s — OK (0 failures, 0 errors, 0 skips) |
| 1 | 3.10 | Ran 104 tests in 69.9s — OK (0/0/0) |
| 2 | 3.13 | Ran 104 tests in 65.4s — OK (0/0/0) |
| 2 | 3.10 | Ran 104 tests in 64.7s — OK (0/0/0) |
| 3 (both at once) | 3.13 | Ran 104 tests in 70.3s — OK (0/0/0) |
| 3 (both at once) | 3.10 | Ran 104 tests in 70.0s — OK (0/0/0) |

No flaky test showed up in 6 runs.

The confirmed reproductions are r01–r11, r14 and r15. Everything I re-ran on 3.10 behaved the same (I spot-checked r01 and r02).

## Confirmed defects

### D1 — HIGH — A review-only task completes on the reviewer's word alone; mandatory and tier-4 checks never run
- Repro: `/tmp/repro/r01_review_skips_mandatory.py` (`r01.out`)
- Setup: an AGENT task with `review: true`, `verify: []`, `tier: 4`, and one mandatory command `gate`. `required_checks()` says `['gate']` would run.
- Output:
  ```
  required_checks for t1 (tier 4): ['gate']
  final state: COMPLETED
  verification row: commands= [] run_ids= [] verdict= PASSED
  runs executed for gate: []
  running gate manually at accepted head: FAILED
  ```
- Cause:
  - `core.claim` (around line 236) lets a reviewer claim when `spec["verify"]` is empty, without looking at `required_checks()` (tier ≥ 4 widening, component-impact widening).
  - `core.submit`, reviewer branch (lines 515–524): when there is no prior PASSED verification (`keep is None`), it writes a **PASSED** `verifications` row with `commands=[]` and `runs=[]`.
  - `verification.revalidate` then has nothing to check.
  - The scheduler takes the same route: `_deterministic` (scheduler.py line 85) skips `verify()` when `review and not verify`, and `dispatch` sends the task straight to a reviewer.
- Effect: "final acceptance runs every mandatory check" (COR-10) and "VERIFIED only through a verifications row bound to … the passing run ids" do not hold on this path. Any task whose review is required ends up accepted without the mandatory checks, as long as its `verify` list is empty.

### D2 — HIGH — Checks run against git-ignored, uncommitted files; the "exact head" verdict is wrong
- Repro: `/tmp/repro/r02_ignored_files_not_dirty.py` (`r02.out`)
- Setup: the agent commits an in-scope `src/.gitignore` containing `needed.txt` and leaves `src/needed.txt` uncommitted. The check needs that file.
- Output:
  ```
  dirty_files seen by harness: []
  state: COMPLETED
  same check on clean checkout of the accepted head: exit 1 check failed: src/needed.txt
  ```
- Cause: `gitops.dirty_files` (gitops.py line 33) runs `git status --porcelain --untracked-files=all` without `--ignored`. The same blind spot is reused by:
  - `verification.snapshot`
  - the executor's `dirty` flag
  - `_validate`
  - `revalidate`

  `.git/info/exclude` hides files the same way without any commit. Ordinary ignored build output (generated code, caches) can also change results without anyone intending it.
- Effect: COR-01 ("a commit or dirty file appearing during checks discards the result"; "bound to the exact head") is defeated. A commit that fails on a clean checkout is accepted.

### D3 — MEDIUM — Script pinning misses common argv shapes, so a candidate can weaken an unpinned check (SEC-07)
- Repro: `/tmp/repro/r03_unpinned_scripts.py` (`r03.out`). Table of argv shapes: `/tmp/repro/r03b_script_files_table.out`.
- In the first three cases the candidate rewrites the check to `sys.exit(0)` and writes `BUG` into `README.md`:

  | argv | `script_files()` | Outcome |
  |---|---|---|
  | `["{python}","-W","ignore","check.py",…]` | `[]` | COMPLETED, no approval |
  | `["{python}","-m","chk_mod",…]` (repo module) | `[]` | COMPLETED, no approval |
  | `["python3.13","check.py",…]` | `[]` | COMPLETED, no approval |
  | control: `["{python}","check.py",…]` | `['check.py']` | BLOCKED (pinned script differs) |

  More cases from the table:
  - `-X dev check.py`, an extension-less script `check`, `pytest`, `make check`: nothing pinned.
  - `node --require ./x.js t.js`: pins `x.js`, not `t.js`.
- Cause: `executor.script_files` (lines 137–155).
  - It stops at the first non-dash argument, so the value of an option that takes one (`-W ignore`) is mistaken for the script.
  - It breaks on `-m`.
  - It matches `INTERPRETERS` exactly, so versioned names like `python3.13` are missed.
  - `config.command_problems` accepts all of these.
- Effect: such scripts are not pinned, so `protected_changes` does not cover them either, and no `protected-change` gate is raised.

### D4 — MEDIUM — A pinned Python script can be subverted by shadowing a module it imports
- Repro: `/tmp/repro/r14_pinned_script_shadowed_import.py` (`r14.out`)
- Setup: `check.py` is pinned. The candidate commits a root-level `pathlib.py` (inside its scope) that exits 0.
- Output: `pins: ['check.py']`, `verify: PASSED state: COMPLETED approvals: []`
- Cause: Python puts the script's folder at `sys.path[0]`. The executor does not use `-P` / `PYTHONSAFEPATH` / `-I`, and pinning covers only the entry file (`executor.environment`, `pin_hashes`).
- Effect: the SEC-07 claim "a candidate cannot pass by weakening its verification script" holds only for the entry file itself.

### D5 — MEDIUM — A manifest command's git can push to local repositories (push-URL rewrite is prefix-based)
- Repros:
  - `/tmp/repro/r04_push_url_forms.py` (`r04.out`): the exact `executor.environment()` env.
  - `/tmp/repro/r04b_push_end_to_end.py` (`r04b.out`): end-to-end through `Harness.run_checks`, inside the network namespace.
- Output (r04):
  ```
  '/tmp/pushtest/bare.git'   exit=128 branch_created_in_bare=False
  '../bare.git'              exit=128 branch_created_in_bare=False
  'file:///…'                exit=128 branch_created_in_bare=False
  'sub/../../bare.git'       exit=0   branch_created_in_bare=True
  remote origin=sub/../../bare.git exit=0 branch_created_in_bare=True
  ```
  r04b: `run: PASSED … * [new branch] HEAD -> agent-branch`, `agent-branch in remote: True`.
- Cause: `executor.PUSH_PREFIXES` / `git_isolation` (lines 49–50, 77–87). `pushInsteadOf` only rewrites URLs that start with `/`, `.`, `~`, a scheme, and so on. A relative path that starts with a subfolder name is not rewritten.
- What still held: network remotes stayed blocked in my tests (ssh disabled, helpers empty, `HTTPS://`/`FILE://` spellings fail because no `remote-HTTPS` helper exists). I could not test against a live HTTPS server.
- Effect: `test_a_command_cannot_push_to_any_branch` and the "every push URL is rewritten" claim are overstated. Any local bare repository, mirror or other clone reachable by a relative path can receive pushes.

### D6 — MEDIUM — `restore` accepts another project's backup and silently rebinds the owner key
- Repro: `/tmp/repro/r06_restore_foreign_backup.py` (`r06.out`)
- Setup: a backup made by an INTRUDER-owned project `evil` is restored into project `synthetic`.
- Output:
  ```
  check_database(foreign backup): []
  after restore, bound owner: 9903… == INTRUDER True
  OWNER trust now refused: this project is bound to owner key 9903…
  INTRUDER trusted project A: True
  ```
- Cause:
  - `db.check_database` / `db.restore` (db.py lines 230–270) check integrity, schema version and the event chain, but not the project id, the bound `owner_public` or the trust record.
  - `cli.cmd_restore` (lines 404–411) unlocks the owner key but never compares its fingerprint with the backup's bound key, and prints nothing about a key change.
- Effect: an owner who restores a planted file (for example from `.harness/backups/`, which an agent can write to) hands the project to another key. That is a SEC-04 bypass through an owner action.

### D7 — MEDIUM — Inputs-scoped evidence reuse makes verification discard itself forever
- Repro: `/tmp/repro/r08_inputs_reuse_stale_loop.py` (`r08.out`)
- Setup: two tasks run the same command with `inputs: ["README.md","check.py"]`.
- Output:
  ```
  scheduler outcome: blocked [{'task': 't1', 'state': 'AWAITING_VERIFICATION', 'why': 'candidate changed during verification (evidence for another checkpoint); result discarded, will re-verify'}]
  verification_discarded events: 500
  second scheduler run: blocked AWAITING_VERIFICATION
  ```
- Cause:
  - `executor.evidence_key` ignores the commit when `inputs` is set, so `Executor.run` reuses a run recorded at another commit (line 329).
  - `core.verify` (lines 724–737) then marks it `stale` and moves the task back to AWAITING_VERIFICATION without forcing `reuse=False`.
  - Every cycle repeats this: 500 discards per scheduler run.
- Effect: a liveness defect (not unsafe). Any declared `inputs` reuse across commits livelocks the task.

### D8 — MEDIUM — Handoff text reaches state.db unredacted through notes, events and approvals
- Repro: `/tmp/repro/r05_secret_leak_notes.py` (`r05.out`)
- Setup: a `ghp_…` token in `recovery_instructions`, `required_human_decisions` and `blockers`.
- Output:
  ```
  token in handoffs.body : 0
  token in tasks.note    : 1
  token in events.data   : 1
  token in approvals     : 1
  token in export        : False
  ```
- Cause: `core.submit` (lines 530–550) copies raw `body` fields (`blockers`, `recovery_instructions`, `findings`, `required_human_decisions`) into `move(note=…)`, which also writes the hash-chained `events` row, and into `request_approval` → `approvals.reason`. It does not use `redact_obj`.
- Effect: the claim "Handoffs … are redacted before storage" holds for `handoffs.body`, exports and packets, but not for these derived copies. The event log is append-only, so the secret cannot be removed afterwards.

### D9 — MEDIUM — The integration worktree of another repository is adopted without checking where it points (COR-06 / COR-09)
- Repro: `/tmp/repro/r10_integration_worktree_adopted.py` (`r10.out`)
- Setup: a commit is planted in `<worktree>@api` on the reserved branch `harness/synthetic/t1@api`. It fixes the `api` check, while the real api baseline still contains `BUG`.
- Output:
  ```
  verify: PASSED state: COMPLETED
  verified checkpoints: {"api":"f21bb2b…","main":"5fbfeb7…"}
  api baseline server.txt still: BUG
  ```
- Cause: `core.checkpoints_for` (lines 634–657) calls `ensure_worktree` without `expected_heads` for non-primary repositories, so a foreign head is not quarantined. The primary worktree gets this check (COR-06); the others do not.
- Classification: planting the commit means writing outside the agent's own worktree, which is partly the documented same-user limit. But it contradicts the reuse/quarantine claim, and the result is that unreviewed, out-of-scope code becomes part of a "verified exact checkpoint".

### D10 — LOW/MEDIUM — The hosted gate reuses a cached ELIGIBLE after the required checks change
- Repro: `/tmp/repro/r15_hosted_cache_ignores_new_requirements.py` (`r15.out`)
- Output:
  ```
  required=[build, security-scan] (scan never ran): RELEASE_ELIGIBLE cached: True
  forced re-read: BLOCKED
  ```
- Cause: `hosted_ci.gate` (lines 132–135) returns any prior ELIGIBLE row for the sha and repository without comparing its `required` list with the current config. `accept()` calls `gate` without `force`.

### D11 — LOW/MEDIUM — The hosted gate accepts results without a SHA, and a file snapshot applies to any SHA
- Repro: `/tmp/repro/r07_hosted_file_source_any_sha.py` (`r07.out`)
- Output:
  - An unkeyed snapshot `{"check_runs":[{"name":"build","status":"completed","conclusion":"success"}]}` makes both `000…` and `deadbeef…` RELEASE_ELIGIBLE.
  - `evaluate` with `head_sha: None` → ELIGIBLE.
  - A successful check run plus a failed commit status with the same name → ELIGIBLE.
- Cause:
  - `FileSource.observe` (line 36: `data.get(sha) if sha in data else data`).
  - `evaluate`: `head_sha not in (None, sha)`, and statuses are ignored whenever a check run exists.
- Effect: the "wrong-SHA results … block" claim does not hold for the file source. The file is owner-configured, which lowers the severity.

### D12 — LOW — The approval's signed `trust_hash` is never enforced
- Repro: `/tmp/repro/r09_approvals.py` (`r09.out`), case 5: an owner-signed approval whose payload has `trust_hash = 000…0` (not the current `7ec65e99…`) still authorizes.
- Cause: `core._approval_valid` (line 865) takes `trust_hash` from the payload itself instead of the current or verified trust hash.
- Effect: an approval granted under an earlier configuration stays valid for the same checkpoint after re-trust. The docs list trust hash among the binding fields.

### D13 — LOW — Scope matching ignores case on case-sensitive filesystems
- Repro: `/tmp/repro/r11_handoff_edges.py` (`r11.out`), `test_case_folded_scope`.
- Output: scope `src/**`, committed `SRC/evil.py` → `ACCEPTED -> AWAITING_VERIFICATION`.
- Cause: `util.path_match` / `_norm` uses `casefold()`. On Linux `SRC/` is a different directory, outside the scope. Unicode folding (for example `ſ` → `s`) widens this further.
- Impact: it creates new paths; it does not overwrite existing out-of-scope files.

### D14 — LOW — A malformed `changed_files` escapes as a TypeError and no rejection is recorded
- Repro: `r11_handoff_edges.py`, `test_unhashable_changed_files`.
- Output: `TypeError escaped submit (not a Refused; rejection rows recorded=0): unhashable type: 'dict'`
- Cause: `core._validate` line 604 (`set(body["changed_files"])`). List element types are never checked.
- Mitigation: `publish_inbox` catches TypeError. Direct callers and the CLI do not.

## Suspected issues not confirmed
- **Agent-written tests run as the user.** `pytest`, `make` and similar commands execute code the candidate controls (conftest.py, Makefile). This is inherent and partly documented ("Approved tests still execute code agents wrote"), but it means SEC-07 really protects only entry scripts.
- **`check_command` only compares executables when one was recorded.** If an executable was missing at trust time, nothing is recorded, and whatever later appears on the sanitized PATH runs unpinned. Not reproduced.
- **Preauthorization expiry is a plain string comparison.** `authorized()` compares `expires_at` with `iso()` as strings. Different formats (`Z` vs `+00:00`, date-only, non-ISO) compare wrongly, and non-string values would raise TypeError inside `accept`. Config validation does not check the format. Not reproduced.
- **A denied approval can block a task permanently.** If the same checkpoint comes back after an owner `retry`, the earlier denied row makes `accept()` move it to BLOCKED again. Not reproduced.
- **Possible TOCTOU between pin check and execution.** The pinned script is hashed in `check_command`, then executed by path. An agent process still running after its handoff could swap it in between. Same-user and cooperative; not reproduced.
- **`_safely` only catches `Refused`.** Other exceptions (sqlite errors, TypeError as in D14) abort the whole cycle. `verify()` leaves VERIFYING tasks for `reconcile` (which recovers them because the verifier pid equals the current pid), so I found no stuck state, but I did not fuzz this.

## Overstated or untested documentation claims
- SECURITY_MODEL, git row: "Enforced for git (including git spawned by a command's scripts) … every push URL is rewritten". Overstated:
  - D5: local relative paths.
  - `/tmp/repro/r13_script_resets_git_env.py`: a script that drops `GIT_CONFIG_*` from its child's environment pushes freely. This is a cooperative boundary, but the doc says Enforced.
- "Script files a command runs (`{python} check.py`, `./run.sh`) are pinned by content hash". Overstated (D3, D4).
- "A task is VERIFIED only through an immutable `verifications` row bound to … the command list and the passing run ids" and COR-10 "tier-4 verification ran every mandatory check". False on the review path (D1).
- COR-01 "a commit or dirty file appearing during checks discards the result". Ignored files are not seen (D2).
- "Handoffs, exports and context packets are redacted before storage". True for those three; derived notes, events and approval reasons are not redacted (D8).
- Approvals "signed over … trust hash". Signed, but not enforced (D12).
- "Missing, pending, … wrong-SHA results … all block". Not for SHA-less results or an unkeyed file snapshot (D11), and a cached ELIGIBLE ignores new requirements (D10).
- COR-08 "`check_database`, `restore`" listed as resolved. Restore does not bind to the project or owner key (D6).
- COR-06 "reuse requires reserved branch and an expected head". Not for integration worktrees (D9).
- Untested claims (no test references them):
  - `security.isolate_home` (the doc itself lists "—")
  - `security.network_isolation: "required"` fail-closed
  - `ci.require_branch_rules`
  - owner key `rebind`
  - the 0600 file mode on POSIX (`test_owner_key_file_is_sealed` exists, but I did not check it asserts the mode)
- SEC-06 "accept() requires it for release checkpoints": the gate applies only when `ci.required_hosted_checks` is non-empty. A tier-4 task with no hosted checks configured is accepted on local verification alone, with no warning. The SECURITY_MODEL wording is accurate; FINDINGS_MATRIX is broader than the code.

## Things I tried that held up
- **Approval forgery** (`r09.out` cases 1–4): an approved row with no signature, an INTRUDER-signed payload, an owner-signed approval that has expired, stripping `expires_at` from the row, and moving the checkpoint to `''` all failed to authorize. The binding of the payload to the row is exact.
- **Handoff identity:** `assignment_generation=True` is refused (bool excluded); generation 0 / stale is refused. Evidence ids `run-run-1`, `-1`, `١`, `1.0`, `None`, `run-000001x` are all refused (`r11.out`).
- **Migrations** (`/tmp/repro/r12_migration_failure.py`, `r12.out`): a migration failing midway rolls back completely (no leftover table or column, version still 2, data intact, a backup is written). A newer schema is refused.
- **Pinning when it applies:** a pinned `{python} check.py` that the candidate weakens is refused (control case in r03). `{python} -u check.py` and `-I` are pinned correctly.
- **Network isolation:** the netns isolation test runs and passes on this host. HTTPS/SSH push routes failed in my env-level tests.
- **Secrets outside D8:** handoff bodies, exports and context packets are redacted (`r05.out`). Run records hold argv, cwd and executable only, never environment values.
- **Test suite:** 104/104 on 3.13 and 3.10, six runs, including two at once, with no flakes.
