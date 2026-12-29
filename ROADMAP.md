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
  P8 --> G1[G1 publish] --> G2[G2 hosted CI, Windows and Linux]
  P8 --> G3[G3 independent audit]
  G2 --> G3
  G3 --> G4[G4 real-agent trial] --> G5[G5 owner acceptance]
```

## Acceptance checklist
- [x] Local regression, demo and V1 pilot on Windows
- [x] Section 33 comparison (`docs/COMPARISON.md`)
- [x] G1 Published; draft PR #1, unmerged (repository public by owner's choice)
- [x] G2 Hosted CI on Windows, Linux, macOS: 55/55 each (historical, at the original publication commit; not
  evidence for the current code)
- [x] G3 Independent audit (`audit/independent-comparison` @ `5bfe353`): received 2026-12-18
- [x] G3a Audit remediation MH2-R00..R13 (`docs/remediation/REMEDIATION_CHECKLIST.md`), regression tests for every
  confirmed finding, independent verification, hosted CI at the exact remediation SHA
- [x] G3c Incremental verification and evidence reuse (owner correction 2026-12-29; MH2-R15/R16): every later
  change verified at Tier 1/2 unless dependency analysis requires more; hosted Tier 4 once at the final SHA
- [x] G3b Independent reassessment QA.01–QA.03 (verdicts REVISE)
- [x] G3d Bounded final remediation IM.01–IM.05 (`docs/remediation/final-corrections/`)
- [x] G3e Owner decisions D.01/IM.06 (implemented: `cryptography` Ed25519) and D.02/IM.07 (V2.0 restricted
  release, documented in `docs/RELEASE_V2_0_RESTRICTIONS.md`)
- [x] G3f Correction-specific verification: QA.01 and QA.03 ROUND-02 PASS at `46401cf`, QA.02 ROUND-03 PASS at
  `06679b7`; QA.04 integration review CONDITIONAL (`audit/qa-04-integration`)
- [x] G3g Release preparation INT.01-INT.04 (`docs/remediation/release-preparation/`)
- [ ] G3h Hosted `required` green at the final SHA
- [ ] G4 Windows desktop and real-agent trial (owner-initiated)
- [ ] G5 Owner acceptance (V2.0, restricted release)

## V2.1 (mandatory before unrestricted or unattended operation)
- [ ] V2.1 Hardened controller/worker isolation, steps V2.1-1..7 in `docs/RELEASE_V2_0_RESTRICTIONS.md`
- [ ] V2.1 macOS support and mandatory macOS verification in the required gate (owner decision D.03)
- [ ] V2.1 Non-blocking external waits and deterministic CI monitoring (owner requirement, 2026-12-29).
  Waits on hosted CI, approvals or other external events must not hold an agent session open. The harness
  records the wait as a resumable state with the exact SHA and run id. It checks status on a bounded,
  deterministic schedule (fixed check count and interval, no open-ended polling), returns control to the
  owner, and resumes on the recorded result. Not built in V2.0.

