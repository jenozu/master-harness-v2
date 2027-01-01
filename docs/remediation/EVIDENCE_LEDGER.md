# Evidence ledger (incremental verification of this remediation)

Owner correction received 2026-12-29 10:35: stop repeating full suites and unbounded reviews; reuse valid
evidence; verify only what changes invalidate. This ledger is the inventory at that checkpoint and the policy
applied afterwards.

## Inventory at the checkpoint (code at `a1cbaed`)
| Evidence | Where / SHA | Still valid for | Invalidated by |
|---|---|---|---|
| Round-1 independent review (14 findings) | `3edd68b`, `verification/round1-*` | approval-forgery, migration-rollback, evidence-id parsing, HTTPS/SSH push results ("held up" list) | its 14 findings: all fixed and re-checked by the round-1 scripts in `verification/final-rerun/` |
| Round-2 independent review (D-variants, NEW-1..6) | `4161dc9`, `verification/round2-*` | D1, D7, D11, D12, D13 verdicts; everything it reported as holding | its findings: fixed or classified residual; re-checked by `verification/final-rerun/` |
| Final re-run of all round-1/round-2 reproductions | code of `a1cbaed`, `verification/final-rerun/` | every finding listed there | a later change to the file that finding concerns |
| Hosted CI, all 6 checks green | `4161dc9`, run 52546635339 | the workflow itself; platforms | any later code change (superseded by the final-SHA run) |
| Hosted CI | `a1cbaed`, run on PR #1: ubuntu 3.10/3.12 and windows green, macOS queued | — | superseded by the final-SHA run |
| Live release gate against GitHub | `4161dc9`, `verification/live-release-gate-4161dc9.json` | `hosted_ci.GitHubSource` and `evaluate` (unchanged since) | a change to `hosted_ci.py` |
| Self-hosted tier-4 regression | `4161dc9` (122/122) | the self-hosting path | superseded by hosted CI at the final SHA |

## Policy applied after the checkpoint
- **No further unrestricted reviews.** Round 2's remaining items are classified below; nothing in them is
  release-blocking under the documented security model, so no round 3 was started.
- **Tier 1/2 locally** for each change: the directly affected test modules, chosen by which modules import
  the changed code (`test_execution`, `test_adversarial_integrity`, `test_verifier_findings` for the
  executor/verification change; `test_incremental` for the new module).
- **Full suite only when dependency analysis cannot justify reuse.** The incremental-verification change
  touched `executor.run` and `core.verify`, which every test exercises, so one full local run was justified
  before pushing. Hosted CI at the final SHA is the mandatory Tier-4 release check and runs once.
- **Hosted runs:** the workflow's `changes` job classifies the *cumulative* pull-request diff (COR-10), so on
  this code PR every push, including a documentation-only one, runs the full matrix; only a PR that is
  documentation-only as a whole skips it. That is deliberately conservative: hosted evidence is not reused
  across commits (backlog B-06).

## What was spent after the checkpoint (measured)
| Activity | Count | Note |
|---|---|---|
| Targeted local test runs | 3 module groups | Tier 1/2 for the change |
| Full local suite | 3 runs (139 tests, ~50 s each) | 1 justified; 1 failure in run 1 was **not captured**, so 2 runs to find it, which did not reproduce it (see below) |
| Targeted timing-sensitive modules | 3 runs | did not reproduce |
| Independent review rounds | 0 | by policy |
| Hosted CI runs | 2 | `e57fb8c` (macOS job cancelled after 15 min without a runner; `required` failed closed) and the final documentation commit, whose cumulative diff runs the full matrix |

**Open:** one unidentified intermittent failure seen in 1 of 3 full local runs at the incremental-verification
code; it did not reproduce in the 2 further full runs or 3 targeted runs. Recorded in the backlog (B-01).
Lesson applied: test output is now always written to a file so a failure is never re-run just to read it.

## Classification of open round-2 items (owner correction §5)
| Item | Class | Disposition |
|---|---|---|
| D5 local-repo push routes (send-pack, pushurl, fetch, bundle) | Non-blocking (documented residual) | same-OS-user filesystem access; remote pushes have no credentials; server-side protection O-02 |
| r13 script clears its own git isolation | Non-blocking (documented residual) | same as above |
| D4 `-m` runner module shadowing | Non-blocking (by design) | the candidate's own code under test |
| NEW-3 `safe_path` default breaks sibling imports | Required specification correction → done | default kept secure, `"safe_path": false` opt-out, documented |
| NEW-5 Unix sockets reachable from netns | Non-blocking (documented residual) | filesystem not isolated |
| NEW-5 capability drop not demonstrated as non-root | Optional | verify on a non-root Linux host (backlog B-02) |
| Suspected: evidence key ignores file mode/symlink type | Optional | backlog B-03 |
| Suspected: value redaction may blank common text | Non-blocking | backlog B-04 |
| Suspected: `-I` on 3.10 drops user site-packages | Non-blocking | documented in SECURITY_MODEL (opt out with `safe_path: false`) |

## Backlog (not part of this assignment)
- B-01 Identify the intermittent local test failure (run with `-v` output kept).
- B-02 Demonstrate capability drop for `network: false` as a non-root user.
- B-03 Include file mode and symlink type in content evidence keys.
- B-04 Limit value-based redaction to values of a minimum entropy/length.
- B-06 Reuse hosted results across documentation-only commits of a code PR (e.g. the harness's own release
  gate reading the previous code SHA's checks), instead of re-running the matrix.
- B-05 Split this repository's single `tests` command into per-area commands with components, so the harness
  can select test modules for itself (today every module imports `core`, so selection would gain little).

## IM.02-R2 (2026-12-29)
Evidence key policy v2 → v3 invalidates all earlier recorded evidence keys. Reused unchanged: QA.01 and QA.03
acceptance, and QA02-F1/F4/F5 as verified in ROUND-02. Re-executed: only the reuse-related tests and the
incremental benchmark (`final-corrections/EVIDENCE.md`, "IM.02-R2"). The earlier "B-03 file mode" backlog item
was already closed by IM.02.
