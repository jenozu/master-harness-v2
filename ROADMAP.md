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

## Dependency graph

```mermaid
graph LR
  P0[0 audit] --> P1[1 core]
  P1 --> P2[2 execution]
  P1 --> P3[3 concurrency]
  P2 --> P4[4 handoffs]
  P3 --> P4
  P4 --> P5[5 orchestration] --> P6[6 verification, CI] --> P7[7 owner interface] --> P8[8 final acceptance]
  P8 --> G1[G1 publish] --> G2[G2 hosted CI, 3 OS]
  P8 --> G3[G3 independent audit]
  G2 --> G3
  G3 --> G4[G4 real-agent trial] --> G5[G5 owner acceptance]
```

## Acceptance checklist
- [x] Local regression, demo and V1 pilot on Windows
- [x] Section 33 comparison (`docs/COMPARISON.md`)
- [x] G1 Published; draft PR #1, unmerged (repository public by owner's choice)
- [x] G2 Hosted CI on Windows, Linux, macOS: 55/55 each
- [x] G3 Independent audit (`audit/independent-comparison` @ `5bfe353`): received 2026-12-18
- [x] G3a Audit remediation MH2-R00..R13 (`docs/remediation/REMEDIATION_CHECKLIST.md`), regression tests for every
  confirmed finding, independent verification, hosted CI at the exact remediation SHA
- [x] G3c Incremental verification and evidence reuse (owner correction 2026-12-29; MH2-R15/R16): every later
  change verified at Tier 1/2 unless dependency analysis requires more; hosted Tier 4 once at the final SHA
- [x] G3b Independent reassessment QA.01–QA.03 (verdicts REVISE)
- [x] G3d Bounded final remediation IM.01–IM.05 (`docs/remediation/final-corrections/`)
- [ ] G3e Owner decisions IM.06 (cryptography) and IM.07 (controller/worker isolation)
- [ ] G3f Correction-specific independent verification (coordinator) (`docs/remediation/REASSESSMENT_INSTRUCTIONS.md`)
- [ ] G4 Real-agent trial (owner-initiated)
- [ ] G5 Owner acceptance

