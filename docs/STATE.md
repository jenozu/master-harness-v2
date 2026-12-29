# Coordinator handoff (machine-readable: `docs/remediation/handoff.json`)

**Status:** audit remediation (MH2-R00..R16, incl. incremental verification) implemented on `build/v2`; independent verification and hosted
3-OS CI recorded in `docs/remediation/`. **Not accepted** — only the owner grants acceptance.

**Git:** draft PR #1 (`build/v2` → `main`), **do not merge**. `main` (`1bfad70`), `build/manus-v2` (`abc5708`),
`audit/independent-comparison` (`5bfe353`) and the original repository were not modified. No force pushes.

**Read first:** `docs/remediation/README.md` → checklist, findings matrix, spec compliance, decisions.

**Latest:** bounded final remediation of QA.01–QA.03 (`docs/remediation/final-corrections/`). Owner
decisions IM.06/IM.07 pending; release scope is cooperative, trusted local workflows only.

## Next
1. Independent reassessment: `docs/remediation/REASSESSMENT_INSTRUCTIONS.md`.
2. Owner gates O-01..O-05 (`docs/remediation/DECISION_REGISTER.md`): separate OS account, branch protection
   with the `required` check, per-project hosted checks, real-provider trial, acceptance.

## Do not
Run `harness trust` or approvals with the owner's key on the owner's behalf, start real-agent trials, merge,
change repository settings, or mark acceptance.

## Resume
Read this, `docs/remediation/handoff.json`, `ROADMAP.md`, `docs/ACCEPTANCE_TESTS.md`, `docs/LIMITATIONS.md`.
Do not redo verified work: every finding has a passing regression test listed in `FINDINGS_MATRIX.md`.

## 2026-12-29 owner decisions
- D.01/IM.06 implemented: owner signing on `cryptography` Ed25519 (key format 2; format 1 handover only). 180 tests OK locally.
- D.02/IM.07: V2.0 is a restricted release (`docs/RELEASE_V2_0_RESTRICTIONS.md`); hardened isolation and non-blocking external waits are V2.1 items in `ROADMAP.md`.

## 2026-12-29 IM.02-R2
QA.01 and QA.03 passed correction verification; QA.02 said REVISE (F2, F3). Both are corrected on `build/v2`
(evidence key policy v3) and await verification: `docs/remediation/final-corrections/` (register, evidence,
`HANDOFF.json`). Without a component map, scoped evidence now counts the whole tree. No acceptance, no merge.
