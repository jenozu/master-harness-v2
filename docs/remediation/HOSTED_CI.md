# Hosted CI with exact-checkpoint provenance

Read independently from the GitHub REST API (`GET /repos/jenozu/master-harness-v2/commits/<sha>/check-runs`);
every row's `head_sha` equals the SHA in its heading. Workflow: `.github/workflows/test.yml` (actions pinned to
SHAs; stable aggregate check `required`).

## Final code checkpoint `e57fb8c5e09127203086eb1b87f9950712ca718a` — run 52555354065
| Check | Result |
|---|---|
| changes | success |
| test (ubuntu-latest, 3.12) | success |
| test (ubuntu-latest, 3.10) | success |
| test (windows-latest, 3.12) | success |
| test (macos-latest, 3.12) | **cancelled** after 15 min queued: no runner was assigned (no steps ran) |
| required | **failure** (failed closed because macOS did not succeed) |

The final documentation commit re-runs the full matrix (cumulative PR diff); its results are in PR #1's
description and `handoff.json` names that SHA as `final_sha`.

## Earlier checkpoints (superseded; kept as provenance)
| SHA | Run | Result |
|---|---|---|
| `a4876f7` | 52541488560 | ubuntu 3.10/3.12, macOS green; **windows failed** (owner prompt blocked on `getpass` with NUL stdin → fixed in `155e01f`); `required` **failed closed** as designed |
| `155e01f` | 52543129855 | ubuntu 3.10/3.12, windows green |
| `4161dc9` | 52546635339 | **all 6 green including `required`** (ubuntu 3.10/3.12, windows, macOS); used for the live release-gate demonstration |
| `a1cbaed` | PR run | ubuntu 3.10/3.12, windows green; macOS queued; superseded by `e57fb8c` |

Pre-remediation reference (audit): run 50208513420 on `0fcdee0`, 55 tests per OS.

## Live release gate
At `4161dc9` the harness verified its own tier-4 task and then read these hosted results for the exact SHA:
with `required_hosted_checks: ["required"]` → RELEASE_ELIGIBLE → COMPLETED; with an extra nonexistent check →
BLOCKED (`nonexistent-check: missing`), task held at VERIFIED. Record:
`verification/live-release-gate-4161dc9.json`.

## Note (owner decision D.03)
The runs above are history. From release preparation on, the matrix is Linux 3.10/3.12 and Windows 3.12; there
is no macOS job. Earlier macOS passes are not a V2.0 compatibility claim.
