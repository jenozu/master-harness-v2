# Bounded final remediation (QA.01, QA.02, QA.03)

**Not accepted.** Owner decisions D.01 (IM.06) and D.02 (IM.07) were approved on 2026-12-29. IM.06 is implemented;
IM.07 is documented: V2.0 is a restricted release for trusted, cooperative agents on controlled, low-risk projects,
and hardened isolation is the mandatory V2.1 milestone.

| File | Contents |
|---|---|
| [CORRECTION_REGISTER.md](CORRECTION_REGISTER.md) | every finding → package, files, regression tests, acceptance criterion, status |
| [EVIDENCE.md](EVIDENCE.md) | what was reused, executed, deferred; incremental measurements |
| [OWNER_DECISIONS.md](OWNER_DECISIONS.md) | IM.06 (cryptography; **approved and implemented**) and IM.07 (isolation; **approved, documentation only, isolation deferred to V2.1**): options considered and the decision record |
| [HANDOFF.json](HANDOFF.json) | machine-readable status for the coordinator |

Regression tests: `tests/test_final_corrections.py` (30 tests), plus updated `tests/test_migration_v1.py` and
`tests/test_ci_multirepo_cli.py`.

## Targeted reassessment instructions
Re-run only these; everything else is unchanged evidence.
- **QA.01:** `python -m unittest tests.test_final_corrections.IM01Acceptance` (from `tests/`: `test_final_corrections.IM01Acceptance`), then your own `targeted_checks.py` and `cache_check.py` with the expectations inverted. Review `harness/core.py` `acceptance`/`finalize`/`_finish_approved`/`reconcile`, `harness/hosted_ci.py` `gate`, `docs/APPROVAL_POLICY.md`, the release-scope note in `docs/SECURITY_MODEL.md`. QA01-03/04 are owner decisions (not implemented).
- **QA.02:** `test_final_corrections.IM02Incremental` and `IM01Acceptance.test_qa02_f4_*`, then your `qa02_*.py` scripts. Review `harness/executor.py` `KEY_POLICY`, `dependency_closure`, `relevant`, `environment_identity`, `key_parts`; `harness/ci.py` evidence labelling; `harness/incremental.py` reasons; `benchmarks/incremental.py`.
- **QA.03:** `test_final_corrections.IM03Scheduler`, `IM04Resources`, `IM05MigrationAndGraph`, `test_migration_v1`, then `qa03_repro.py` (its five assertions should now fail as intended). Review `harness/scheduler.py` `run`/`cancel_all`/`_budget`, `harness/adapters.py` `wait_stopped`, `harness/core.py` `reserve`/`run_checks`/`verify`, `harness/db.py` v3, `harness/discover.py` `plan_from_v1`, `harness/graph.py`.

## Owner decisions D.01 / D.02
- `../../OWNER_KEY_MIGRATION.md`: IM.06, implemented
- `../../RELEASE_V2_0_RESTRICTIONS.md`: IM.07, restricted V2.0 and the V2.1 roadmap
- Targeted check for QA.01 (QA01-04): `python -m unittest tests.test_owner_crypto test_adversarial_security.OwnerAuthorization`; confirm `harness/authz.py` has no custom primitive left except the format-1 handover path.
