# Independent reassessment instructions (for GPT or any reviewer)

> Historical: written before owner decision D.03. A macOS job is no longer part of the gate; see
> `release-preparation/REPORT.md` for the current check list.

You are reassessing Candidate A after remediation. Do not rely on the implementer's summaries; verify.

## Pin the checkpoint
1. `git fetch origin build/v2 audit/independent-comparison build/manus-v2 main`
2. Use the exact SHA from `docs/remediation/handoff.json` → `final_sha` (also in PR #1). Confirm
   `git rev-parse origin/build/v2` equals it or descends from it with docs-only commits
   (`git diff --stat <final_sha> origin/build/v2`).
3. Confirm preserved baselines are unchanged: `main` `1bfad70`, `build/manus-v2` `abc5708`,
   `audit/independent-comparison` `5bfe353`; original `jenozu/master-harness` `9d52e9c`.

## Re-run
```
python -m unittest discover -s tests -v          # 131 tests; Python 3.10+; stdlib only
python examples/demo/run_demo.py                  # end-to-end synthetic project
```
Self-hosting check (uses a throwaway key; it is not an owner approval):
```python
from harness import authz; from harness.core import Harness; from harness.scheduler import Scheduler
h = Harness("."); h.trust(authz.Signer(authz.generate(2048))); print(Scheduler(h, {}).run()["outcome"])
```
Run that in a disposable clone (it creates `../<repo>.worktrees/`).

## Hosted CI
For the final SHA, read `GET /repos/jenozu/master-harness-v2/commits/<sha>/check-runs`. Expected checks:
`changes`, `test (ubuntu-latest, 3.12)`, `test (ubuntu-latest, 3.10)`, `test (windows-latest, 3.12)`,
`test (macos-latest, 3.12)`, `required`, all `completed/success` with `head_sha` equal to the SHA. Recorded
results: `HOSTED_CI.md`.

## What to attack
Start from `FINDINGS_MATRIX.md` (each finding → files → tests) and `SECURITY_MODEL.md` (which controls are
claimed **enforced** vs **cooperative**). Priority targets:
- `harness/core.py`: `accept`, `_finish_approved`, `decide`, `authorized`, `_approval_valid`, `verify`, `_validate`
- `harness/verification.py`: `revalidate`, `EvidenceValidator.problems`
- `harness/executor.py`: `check_command`, `script_files`, `environment`, `git_isolation`, `reconcile_runs`
- `harness/authz.py`: key sealing and RSA-FDH (not cryptographer-reviewed; treat as a finding area)
- `harness/hosted_ci.py`: `evaluate`, `gate` caching
- `harness/db.py`: `_migrate`, `restore`

Score against the original specification (`master-harness-v2.md`), not against the earlier audit score.
`SPEC_COMPLIANCE.md` lists the implementer's own status per § with gaps; check the gaps are honest.

## Out of scope for the implementer (owner gates)
O-01 separate OS account, O-02 branch protection with `required`, O-03 per-project hosted checks, O-04
real-provider trial, O-05 acceptance. The implementer did not and could not perform these.
