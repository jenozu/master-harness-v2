# Acceptance tests

Run `python -m pytest -q`. The initial suite exercises AC-04 (atomic claims), AC-06 (auditable state), AC-08/AC-09 (approved execution and evidence), AC-10 (dependency readiness), AC-11 (stale handoffs), and AC-20 foundations. The full catalog is in `MASTER_SPECIFICATION.md`.

Remaining phase gates require expanded tests for worktrees/scope locking, complete state-transition authorization, CI impact planning, approvals, security redaction, multi-repository integration, dashboard, and the complete synthetic end-to-end scenario. These are tracked as implementation work, not silently treated as complete.
