# Roadmap and master checklist

Authoritative spec: `master-harness-v2.md`. Resume point and handoff: `docs/STATE.md`.
Reference (read-only): jenozu/master-harness @ `9d52e9cfe8e63e5de023cb5836416d11ef638414`.

Mark a box only when tests for it pass.

| Phase | Depends on | Status |
|---|---|---|
| 0 Reference audit, architecture | - | [x] |
| 1 Persistent core (db, config, state machine, graph, events, CLI) | 0 | [x] |
| 2 Local execution (manifest, discovery, executor, evidence, launchers) | 1 | [x] |
| 3 Concurrency (claims, leases, fencing, worktrees, scopes, recovery) | 1 | [x] |
| 4 Handoffs and sessions (validation, packets, adapters) | 2, 3 | [x] |
| 5 Orchestration (scheduler, approvals, limits) | 4 | [x] |
| 6 Verification and CI (tiers, reuse, impact, multi-repo) | 5 | [x] |
| 7 Owner interface (dashboard, docs, examples) | 6 | [x] |
| 8 Final acceptance (regression, stress, e2e, pilot, security) | 7 | [ ] |
