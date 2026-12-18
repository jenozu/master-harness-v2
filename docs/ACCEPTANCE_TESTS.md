# Acceptance tests (spec §32)

`python -m unittest discover -s tests`

| Requirement group | Tests |
|---|---|
| Concurrency | `test_concurrency.py`, `test_end_to_end.Stress` |
| Dependency scheduling | `test_scheduling.py` |
| Local execution | `test_execution.py` |
| Recovery | `test_recovery_security.Recovery`, `test_concurrency` (expired and stale claims) |
| Autonomous progression | `test_end_to_end.EndToEnd`, `.ProcessAgents`, `test_scheduling`, `test_recovery_security` |
| CI optimisation | `test_ci_multirepo_cli.Impact` |
| Security | `test_recovery_security.Security`, `test_execution` |
| Multi-repository, CLI, dashboard | `test_ci_multirepo_cli` |
| Examples | `test_examples.py` |

The end-to-end demo (`examples/demo/run_demo.py`) covers parallel tasks, a shared-file serialisation, a failing
test, a vanished worker, a usage limit, a human decision with independent work continuing, and final
integrated acceptance.

Partly demonstrated: "independent tasks run concurrently" is shown by simultaneous claims and a parallel check
pool, not by timing. "Branch protection is not silently bypassed" holds because the harness cannot merge and
lists hosted checks as required.
