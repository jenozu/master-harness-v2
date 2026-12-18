# Task schema

A task has a stable ID, project and phase IDs, objective, execution type, state, file scope, acceptance criteria, retry policy, generation, and update timestamp. Dependencies identify prerequisite tasks and their dependency type. Legal task states and acceptance semantics are defined in `MASTER_SPECIFICATION.md`.

The initial SQLite implementation persists this schema directly and records every creation, dependency, claim, release, state change, expiry, and execution event.
