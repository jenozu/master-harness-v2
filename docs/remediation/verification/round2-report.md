# Independent verification, round 2: Master Harness V2 @ 4161dc9931392a07d7a212cc15a5f497a8482195

## Environment and commands

- Clone: `git clone /home/claude/master-harness-v2 /tmp/iv2 && git checkout 4161dc9`. I did not modify `/tmp/iv2` (`git status` is clean) or the source repository (it is still at `4161dc9` and clean).
- Interpreters:
  - Python 3.13 (`python3`, `/usr/local/bin/python3.13`)
  - Python 3.10.20 (`/root/.local/share/uv/python/cpython-3.10-linux-x86_64-gnu/bin/python3.10`)
- Host: Linux. Unprivileged network namespaces work (the netns test runs and is not skipped). The verifier ran as uid 0. I checked capabilities separately as uid 65534 via `setpriv`.
- Scripts are in `/tmp/repro-r2/`:
  - `common.py` imports `tests/support.py` from `/tmp/iv2`.
  - Each script's output is saved next to it (`*.out`).
  - Round-1 scripts were copied to `/tmp/repro-r2/r1/` with the path changed to `/tmp/iv2`. Their outputs are `/tmp/repro-r2/r1/rNN.r2.out`.
- Run any script with `cd /tmp/repro-r2 && python3 <script>.py`.
- No network, paid APIs or AI CLIs were used.

## Test results

Command: `python -m unittest discover -s tests`. Logs are in `/tmp/repro-r2/logs/`. The 3.13 and 3.10 runs went at the same time.

| Run | Interpreter | Result |
|---|---|---|
| 1 | 3.13 | Ran 122 tests in 57.4s, OK (0 failures, 0 errors, 0 skips) |
| 2 | 3.13 | Ran 122 tests in 50.7s, OK |
| 1 | 3.10 | Ran 122 tests in 57.0s, OK |
| 2 | 3.10 | Ran 122 tests in 50.4s, OK |

- No flakes in 4 runs.
- One `ResourceWarning` (an unclosed sqlite connection) on 3.13. It is harmless.

## Round-1 reproductions re-run at 4161dc9

Every round-1 reproduction is now refused or blocked:

| Repro | Now |
|---|---|
| r01 | reviewer claim refused: "deterministic checks have not passed yet" |
| r02 | BLOCKED |
| r03 | all four shapes BLOCKED "pinned script differs", including `-m chk_mod` and `python3.13` |
| r04/r04b | every listed URL form exit 128, `agent-branch in remote: False` |
| r05 | the token appears 0 times in every table |
| r06 | "backup belongs to project 'evil' …; bound to a different owner key" |
| r07 | all four cases BLOCKED |
| r08 | `complete`, 1 run |
| r09 | case 5 now `False` |
| r10 | BLOCKED |
| r11 | case-folded scope refused; dict element refused |
| r14 | FAILED |
| r15 | BLOCKED, `cached: False` |

r12 and r13 behave as in round 1. r13 is documented as residual.

## Per-defect status

| ID | Status | Variant scripts → result |
|---|---|---|
| D1 | **Fixed** | `v_d1_variants.py` (`v_d1.out`): tier-4 `review:true`, `verify:[]`, failing mandatory gate run through the scheduler → the gate runs and FAILS; the task does not complete. With a passing gate, the review then gives COMPLETED (no regression). |
| D2 | **Fixed-incomplete** | `v_d2_ignored_variants.py` (`v_d2.out`): all four COMPLETED, and all fail on a clean checkout. **(a)** data file `src/.cache/needed.txt` hidden by the allowed `**/.cache/**`. **(b)** a sourceless `helper.pyc`, allowed by `**/*.pyc`, imported by tests under `-m unittest`. **(c1/c2)** a tracked file hidden with `git update-index --assume-unchanged` / `--skip-worktree`: the worktree differs from the commit and is invisible to `status`. Also `n_reuse_ignored_evidence.py` (NEW-3): reused evidence that was produced with ignored files present. |
| D3 | **Fixed-incomplete** | `v_d3_d4_pinning.py` (`v_d3_d4.out`). **`{python} sub/../check.py`**: pins=[], weakened check.py → COMPLETED, no approval. **`{python} -m pkg.chk`**: pins only `pkg/chk.py`; a weakened `pkg/__init__.py` runs first → COMPLETED. **Table, wrong or missing pins:** `pypy3 check.py`→[], `python3-dbg check.py`→[], `php -d x=1 t.php`→`['x=1']`, `deno run t.ts`→`['run']`, `bun run t.js`→`['run']`, `node --inspect-port 9229 t.js`→`['9229']`. `config.command_problems` accepts all of them. **Attached `-mchk_mod`** (`v_d3_attached_m.out`): pins `README.md` instead of the module. |
| D4 | **Fixed-incomplete** | `v_d3_d4_pinning.py`. **`{python} -m chk_mod`** plus a committed `pathlib.py` → COMPLETED (no `-P` for `-m`). **`{python} check.py README.md -m`** (a plain script command whose *argument* is `-m`) → `python_safe_flag`=[] → shadowed → COMPLETED; this contradicts the doc's "Enforced for `{python} script.py`". `v_d4_versioned.py` (`v_d4_versioned.out`): harness on 3.10, command `python3.13 check.py` (pinned) → no safe flag because exe ≠ sys.executable → shadowed → COMPLETED. |
| D5 | **Fixed-incomplete** | `v_d5_push_routes.py` (`v_d5.out`), exact `executor.environment()` env, unmodified. **Landed in the bare repo:** `git send-pack <path>`; `git -c remote.x.pushurl=<path> push x`; `remote.origin.pushurl` in repo config + `git push origin` (pushInsteadOf is not applied to an explicit pushurl); target-side `git -C bare fetch <work>` and `git bundle` + fetch. **Blocked:** `--receive-pack`. `v_d5_end_to_end.py` (`v_d5_e2e.out`): a trusted manifest command run by the harness (`network_enforced: True`) puts both `via-send-pack` and `via-pushurl` branches into a local bare repo. |
| D6 | **Fixed-incomplete** | `v_d6_restore_variants.py` (`v_d6.out`), calling `restore()` exactly as `cmd_restore` does. **(a)** a foreign INTRUDER backup with its `trust_record`/`owner_public` meta rows deleted: `check_database` = [], identity (None, None), restore ACCEPTED, then INTRUDER trusts the project (TOFU). **(b)** a foreign INTRUDER backup claiming the same project id, restored into a live database that has no owner bound yet (fresh clone or new machine): ACCEPTED. The project is then bound to INTRUDER, and OWNER trust is refused. `cmd_restore` unlocks the owner key but never compares it with the backup's key. |
| D7 | **Fixed** | `v_d7_d13.py` (`v_d7_d13.out`): two repositories, inputs-scoped commands in both, dependent tasks → `complete`, 2 runs (B reused both), 0 discards. |
| D8 | **Fixed-incomplete** (low) | `v_d8_other_paths.py` (`v_d8.out`). **(a)** a rejected handoff's `handoffs.reason` echoes agent text unredacted (an evidence id containing a `ghp_` token → full token in the db). **(b)** continuation notes are cut at `[:1500]` (core.py:547) *before* redaction, so a token straddling the cut leaves a 19-character prefix that is not redacted. |
| D9 | **Fixed-incomplete** (see NEW-1) | Round-1 shape fixed. `v_d9_preplanted_branch.py` (`v_d9.out`): if the reserved branch exists *before* the harness creates the worktree, the planted head is adopted for the integration worktree (**c**), and also for primary worktrees (**a**, **b**). |
| D10 | **Fixed-incomplete** | `v_d10_d11_gate_cache.py` (`v_d10.out`): cached RELEASE_ELIGIBLE (`cached: True`) is returned after **(a)** replacing `[build]` with `[security-scan]`, **(b)** swapping `[build,lint]` for `[build,security-scan]`, **(c)** pointing the file source at a different file with no results, **(d)** turning on `require_branch_rules`. Forced re-read → BLOCKED in all four. Cause: hosted_ci.py:159 drops the cache only if `prior ⊂ required` (strict subset) or the source *type* changed. |
| D11 | **Fixed** | r07 cases all BLOCKED. No new SHA-less or unkeyed route found. |
| D12 | **Fixed** | r09 case 5 → False. `_approval_valid` uses the current trust hash. |
| D13 | **Fixed** | `v_d7_d13.py`: renames `src/a.txt→SRC/a.txt`, `docs/a.txt→src/a.txt` and `Src/a.txt→src/a.txt` are all refused, because both rename names are scope-checked. |
| D14 | **Fixed-incomplete** (low) | `v_d14_malformed.py` (`v_d14.out`). **(a)** reviewer `verdict:"reject"`, `findings: 5` → `TypeError` escapes `submit` *after* `_validate`; 0 rejections recorded; the reviewer claim stays active; the task is left in VERIFYING. **(b)** `known_limitations` nested 3000 deep (`json.loads` accepts this on 3.13) → `RecursionError` escapes; 0 rejections recorded. |

## New confirmed defects

### NEW-1 — HIGH — A pre-created reserved branch is adopted as the task's base; the planted commit skips scope, protected-path and baseline checks
- **Repro:** `/tmp/repro-r2/v_d9_preplanted_branch.py` → `v_d9.out`. The branch is planted with plain `git branch` in the shared repository, which any agent can do from its own worktree because refs are shared.
- **Output:**
  ```
  [a] state: COMPLETED | base_sha == planted: True | approvals: [] | accepted head contains: ['.github/workflows/ci.yml', 'src/backdoor.py'] | quarantine rows: 0
  [b] baseline README: BUG | state: COMPLETED | verified head == planted: True
  [c] api baseline server.txt: BUG | state: COMPLETED | verified api checkpoint == planted: True
  ```
- **Cause:**
  - `gitops._ensure_worktree` (gitops.py:100–126): when the worktree folder does not exist but `refs/heads/<branch>` does, it runs `git worktree add path branch` without comparing the branch head to `base` or `expected_heads`.
  - `core._prepare_worktree` (core.py:309/317): for a fresh task it sets `base = gitops.rev(path)`, which is the planted head. `changed_files`, the scope check and `protected_changes` then diff against the planted commit.
  - `checkpoints_for` records `integration_head` *after* adopting the branch.
- **Effect:**
  - (a) An honest AGENT task is accepted with an unapproved `.github/**` change and an out-of-scope file.
  - (b) A SCRIPT/regression task verifies a commit that is not the baseline.
  - (c) The D9 repro still succeeds if the plant happens before the first `checkpoints_for`.
- This contradicts COR-06 ("reuse requires reserved branch and an expected head") and the D9 fix claim.

### NEW-2 — MEDIUM (functional regression) — A check that writes a git-ignored output file can never be accepted
- **Repro:** `/tmp/repro-r2/n_regress_ignored_output.py` → `n_regress.out`. The check writes `build/report.txt`; `.gitignore` contains `build/`. Same result on 3.13 and 3.10.
- **Output:**
  ```
  verify #1 -> PASSED | state: AWAITING_VERIFICATION | re-verification needed: candidate worktree has uncommitted changes: {'main': ['build/report.txt (ignored)']}
  verify #2 -> BLOCKED | state: BLOCKED | candidate has uncommitted changes: {'main': ['build/report.txt (ignored)']}
  ```
- **Cause:**
  - The D2 fix makes `revalidate` and the *pre*-check snapshot count ignored files (verification.py `snapshot`, core.py `verify`).
  - The checks' own outputs are ignored files. Common ones are `build/`, `dist/`, `*.egg-info`, `.coverage`, `htmlcov/`, `target/` and `*.log`, and none of them is in `IGNORED_OK`.
  - The post-check snapshot (core.py:738) does not count ignored files, so the check "passes" and then poisons its own worktree.
- **Workaround:** `security.allowed_ignored`. The default behaviour breaks ordinary build or coverage checks.

### NEW-3 — MEDIUM (regression) — `-P`/`-I` breaks pinned scripts that import their own package or sibling modules
- **Repro:** `/tmp/repro-r2/n_regress_safe_path.py` → `n_regress.out`. Same on both interpreters.
- **Output:**
  ```
  plain python ['tools/check_all.py'] -> 0 helper ok
  plain python ['runtests.py'] -> 0 pkg 1
  tools FAILED | ModuleNotFoundError: No module named 'helper'
  root  FAILED | ModuleNotFoundError: No module named 'mypkg'
  ```
- **Cause:** `executor.python_safe_flag` (executor.py:214) adds `-P` (or `-I` on 3.10) to every `{python} script.py` command. The script folder is no longer on `sys.path`, which breaks the `manage.py` / `runtests.py` / `tools/x.py` patterns.
- Related: the attached form `{python} -mchk_mod` gets `-P` (the `"-m" in argv` test misses it) and fails with "No module named chk_mod" (`v_d3_attached_m.out`). It is also pinned wrongly (see D3).

### NEW-4 — MEDIUM — Evidence produced with ignored files present is recorded clean and reused (a D2 route through reuse)
- **Repro:** `/tmp/repro-r2/n_reuse_ignored_evidence.py` → `n_reuse_ignored.out`.
- **Output:**
  ```
  manual run in primary: PASSED dirty recorded: 0
  SCRIPT task state: COMPLETED | worktree has local.cfg: False | runs: [(1, None)] | reused events: 1
  same check actually run in the task worktree: 1 check failed: local.cfg
  ```
- **Cause:**
  - `Executor.run` (executor.py:398) sets `dirty` from `gitops.dirty_files` only, not `ignored_files`.
  - A `harness checks run` in the owner's checkout, which has a git-ignored local file, gets `dirty=0`.
  - Any later run with the same evidence key reuses it. That is the tree for commands without `inputs`, or just the inputs for commands with them.

### NEW-5 — LOW — Network namespace: commands keep a full capability set, and filesystem Unix sockets reach host services
- **Repro:** `/tmp/repro-r2/n_netns_probe.py` → `n_netns.out`, plus the direct `setpriv --reuid=65534 … unshare --net --map-current-user --keep-caps -- python -I netns_exec.py python -c …` (output below).
- **Output:**
  - As non-root uid 65534 inside the harness's netns: `CapEff: 000001ffffffffff`, `CapAmb: 000001ffffffffff`. Outside: `CapEff: 0`.
  - From a `network: false` command with `network_enforced: True`: `unix: host service got: hello from netns`. TCP to host loopback was refused, as expected.
- **Cause:** `netns_prefix` prefers `--keep-caps` (executor.py:257), which raises the ambient set.
- **Effect:**
  - The netns_exec.py:5 docstring ("dropped by the exec of a non-root program") is false. I found no escape from those capabilities; they are scoped to the child user namespace.
  - Unix-socket services stay reachable: a local proxy, docker.sock, or ssh-agent (`SSH_AUTH_SOCK` is stripped, but the socket path can be found). "No network" therefore does not cover them.

### NEW-6 — LOW — D5 bypass routes through inherited-environment git
Full detail is under D5 above: send-pack and pushurl, end to end through the harness. I list it separately because SECURITY_MODEL calls this "Enforced against inherited-environment git … **every** push URL is rewritten". An explicit `pushurl` (in repository config or via `-c`) and `git send-pack` both skip the rewrite. An owner repository that already has a local `pushurl` configured is reachable without any deliberate environment change.

## Suspected but not confirmed
- **D1-fix refusal path:** `submit` raises `Refused` inside the transaction for a reviewer approve without a PASSED verification at head. The reviewer's handoff is rolled back with **no rejection row**, the claim stays active, and the task stays VERIFYING (`n_reviewer_refused_state.py`). I reached this only by inserting a FAILED verification row by hand. I found no natural route to it.
- **Integration worktree false quarantine:** `checkpoints_for` sets `integration_head` only after all predecessor merges. If the first merge succeeds and a later one conflicts, the next call should quarantine the harness's own merge commit as "foreign". I read this from the code and did not reproduce it.
- **Evidence key ignores file mode and symlink type:** it uses blob shas only (`gitops.tracked`). For inputs-scoped reuse, a mode-only change (for example losing an executable bit) keeps the same key. Not reproduced.
- **Value-based redaction is now applied to every event and note:** an environment variable whose name matches `SECRET_NAME` (for example `*AUTH*`) and whose value is common text (a path, a project id) would be blanked across the event log. Not reproduced.
- **On 3.10, `-I` also drops user site-packages and `PYTHON*` variables:** tools installed with `pip --user` stop importing for pinned scripts. Not reproduced.
- **Other malformed shapes:** a hosted file snapshot whose top level is a JSON list raises `AttributeError` (not a `HarnessError`) in `FileSource.observe`, which would escape `gate`/`accept`. Found by reading the code; not run.

## Documentation claims that are overstated
- **SECURITY_MODEL, ignored files:** "an ignored file … other than known caches … is not verified". Known-cache folder names can carry data (D2a, D2b). `assume-unchanged`/`skip-worktree` hide changes without any ignore rule (D2c). Reused evidence skips the check entirely (NEW-4).
- **Pinning:** "an interpreter's script argument … versioned interpreters … `-m module` when the module is a repository file". These are missed:
  - `..` paths
  - `pypy3` and `python3-dbg`
  - deno/bun subcommands
  - php `-d`
  - node `--inspect-port`
  - attached `-mX`
  - `pkg/__init__.py` for `-m pkg.mod`
- **D4 row, "Enforced for `{python} script.py` commands":** not when the script's arguments contain `-m`, and not when the interpreter is not the harness's own `sys.executable`.
- **Git row, "every push URL is rewritten … Enforced against inherited-environment git":** false for an explicit `pushurl` and for `git send-pack` (D5/NEW-6).
- **"a cached answer is not reused when the required list or the source changes":** false for a replaced or swapped required check, a different file path or repository of the same source type, and a newly enabled `require_branch_rules` (D10).
- **"`restore` accepts only a backup of the same project bound to the same owner key":** false for a backup with no identity rows, and for a live database that is not yet bound (D6).
- **"integration worktrees must be exactly where the harness left them" / COR-06:** not when the reserved branch exists before the worktree does (NEW-1).
- **"Handoffs … task notes, the event log and approval reasons are redacted":** `handoffs.reason` is not redacted, and the truncate-then-redact order leaks prefixes (D8).
- **INDEPENDENT_VERIFICATION.md, D14:** "unexpected errors become recorded rejections". Only errors inside `_validate` do (D14a/b).
- **netns_exec.py docstring:** "Capabilities … are dropped by the exec of a non-root program" is false (NEW-5).
