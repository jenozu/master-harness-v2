# Candidate B (Manus, `build/manus-v2` @ `abc5708`) adoption and rejection decisions

Policy from the audit §9: Candidate A stays canonical; adopt only components with a demonstrable improvement;
no wholesale import of B's `cli.py`, `store.py`, `executor.py`, `handoff.py`, `scheduler.py`. B's branch was
read, never modified.

| B component | Decision | Rationale | Where |
|---|---|---|---|
| Relational `projects` table | **Adopted (redesigned)** | A kept the project model only in JSON manifests. A durable, foreign-keyed snapshot lets the database be checked on its own and records which trust hash and owner key the state belongs to | `db.py` v2 `projects`; `core._snapshot_model` |
| Relational `dependencies` with `dependency_type` | **Adopted (redesigned)** | Same reason. A's kinds (`implemented`/`verified`/`accepted`) are kept and enforced by a CHECK constraint, fixing B's defect where the type was stored but ignored (COR-04) | `task_dependencies` |
| Repositories and phases as rows | **Adopted** (A design, B's normalization idea) | Integrity of multi-repo and phase-dependency references | `repositories`, `phases`, `phase_dependencies` |
| Explicit `schema_version` concept | **Adopted in A's form** | A's `PRAGMA user_version` plus a real migration chain; B inserted a version row but never migrated (COR-08) | `db.Store._migrate` |
| `CommandSpec.resource_class` | **Adopted (field)** | Spec §9 requires a per-command resource class; validated against a fixed list | `config.COMMAND_DEFAULTS`, `RESOURCE_CLASSES` |
| `CommandSpec`/`ExecutionResult`/`Handoff` dataclasses and `StrEnum` states (`models.py`) | **Rejected as code; idea adopted** | A serializes rows and JSON dicts end to end; converting to dataclasses would touch every module without fixing a defect. `StrEnum` needs Python 3.11 (A supports 3.10). The useful part — a complete, typed handoff contract — is adopted as `HANDOFF_FIELDS` with type validation, which also covers fields B's `Handoff` lacked (`session_id`, `contracts_changed`, `tests_executed`, …) | `core.HANDOFF_FIELDS` |
| AC-01..AC-25 crosswalk (`MASTER_SPECIFICATION.md`) | **Adopted as a non-authoritative column** | Helpful coverage tracker; the original spec stays authoritative and every row maps to its § | `SPEC_COMPLIANCE.md` |
| Conservative owner decisions recorded in B's spec | **Considered** | Consistent with A's approval policy; no new rule needed | — |
| B examples (`examples/*.json`) | **Rejected** | A's six examples are runnable projects tested by `test_examples.py`; B's are single config files with no plan | — |
| `store.set_state` / CLI `task state` | **Rejected** | SEC-01: unrestricted transitions | — |
| `CommandRegistry.register(approved=True)` | **Rejected** | SEC-02: self-approval | — |
| `store.recover_expired` | **Rejected** | COR-02: frees live workers | — |
| `handoff.validate_handoff` | **Rejected** | COR-03: no claim/session/git binding | — |
| `LocalExecutor` | **Rejected** | no redaction, records only after finishing (COR-11), caller fingerprints | — |
| B CLI UX patterns | **Rejected** | A's CLI is a superset; no pattern found that A lacks | — |
| B tests | **Re-expressed** | B's assertions (same-task claim, dependency gating, handoff generation) are covered, more strictly, by A's suites and the new adversarial tests | `tests/test_adversarial_*` |
