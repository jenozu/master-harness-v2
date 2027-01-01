# Comparison with master-harness V1 (spec §33)

V1 = jenozu/master-harness at `9d52e9cfe8e63e5de023cb5836416d11ef638414`. Reproduce:
`python benchmarks/compare.py --reference <clone>`.

## Measured (Windows 11, Python 3.12.10, 10 trivial script checks, one run each)

| Scenario | V1 | V2 |
|---|---|---|
| All pass | 10/10, exit 0, 1.53 s | 10/10, exit 0, 2.31 s |
| 2nd check fails | **1**/10 done, exit 1, 0.31 s | **9**/10 done, exit 3, 2.21 s |
| Everything behind a human task | 0 done, exit **0**, 0.07 s | 0 done, exit 3, 0.01 s |
| Run again with nothing new | 0.07-0.15 s | 0.01 s |

Read with care:
- V2 is slower per check (about 0.23 s against 0.15 s here): it builds a worktree and records hashed evidence.
- Timings are **not like for like**: V1 is timed as a new process, V2 in-process (no interpreter start). Do
  not compare the rerun or blocked timings. One sample each, no variance measured.
- The behavioural differences (tasks done, exit code) are the reliable part.

## §33 metrics for V2

From one demo run (`examples/demo/run_demo.py`, mock agents): 10 agent assignments, 1 deterministic
assignment, 9 local commands, 1 failed execution, 3 recovery events, 1 human decision, 4.5 s approval wait,
9.0 s end to end, 0 reused results, 0 duplicate executions avoided.
Pilot on a clone of V1: its suite 124 s on first run, 0.1 s when evidence was reused.

| Metric | Comparison with V1 |
|---|---|
| AI and deterministic assignments, commands, failures, recoveries, approval wait | V1 records no comparable counts |
| Reused results / avoided duplicates | V1 does not rerun `done` tasks but has no evidence to reuse on a new commit |
| Concurrent throughput | **not measured**; V1 has no claims, so parallel use is uncoordinated |
| Proposed CI job reductions | **not measured**; V1 has no planner and no V2 project with real hosted jobs exists |
| Token or money savings | not observable; none claimed |

## Structural (from source, not measured)
V1 verifies app-code changes with a model (verifier agent) and needs a model session to move between phases.
V2 needs a model only to write or review. How much usage that saves has not been measured.
