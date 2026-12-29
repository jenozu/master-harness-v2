# Master remediation checklist (machine-readable: `checklist.json`)

Started 2026-12-29 from `build/v2` @ `dc43d5e` (the audited checkpoint; verified unchanged). Audit:
`audit/independent-comparison` @ `5bfe353`. Candidate B `build/manus-v2` @ `abc5708`, original
`jenozu/master-harness` @ `9d52e9c`: read only. `main` @ `1bfad70`: untouched.

## Reconciliation with the roadmap
The audit tasks MH2-R00..R14 sit inside roadmap **phase 8 / gate G3** (independent audit → fix findings).
Phases 0–7 stay done; G4 (real-agent trial) and G5 (owner acceptance) remain owner gates.

Dependency review of the audit's proposed graph: no cycles. One contradiction: R05 has exclusive ownership of
`core.py`, while R03, R04 and R08 need edits in it. Resolved by serial implementation by one agent with
separate independent verification (decision D-12). Files the audit proposed but which were not needed under
that name: `handoff_service.py`, `acceptance.py`, `models.py` (see CANDIDATE_B_DECISIONS, D-11); their
content lives in `core._validate`, `verification.py` and `HANDOFF_FIELDS`.

## Tasks
Status: ✅ done and verified by executed tests · 🟡 done with documented residual · ⏳ owner/hosted gate.

| ID | Pri | Findings | Spec § | Depends | Files (single owner: implementer) | Acceptance | Evidence | Commit | Status |
|---|---|---|---|---|---|---|---|---|---|
| MH2-R00 Requirements & trust register | P0 | all | 1–38 | — | `docs/remediation/*` | every § mapped; decisions recorded | `SPEC_COMPLIANCE.md`, `DECISION_REGISTER.md` | final docs commit | ✅ |
| MH2-R01 Schema/migrations | P0 | COR-08 | 14 | R00 | `harness/db.py` | upgrade v1→v2 with data, rollback on failure, FK + integrity, backup/restore | `Migrations.*` | `aa51810` | ✅ |
| MH2-R02 Graph/transitions | P0 | SEC-01, COR-04 | 15 | R00, R01 | `state.py`, `graph.py`, `config.py` | illegal/unauthorized transitions refused; typed deps; cycles | `GraphAndOwnership.*`, existing suites | `aa51810`, `2e6126e` | ✅ |
| MH2-R03 Handoff fencing + typed contract | P0 | COR-03 | 16 | R01, R02 | `core.py` (`_validate`, `template`) | wrong claim/agent/session/generation/SHA/path/worktree/phase/evidence refused and logged | `Handoffs.*`, `Evidence.*` | `aa51810` | ✅ |
| MH2-R04 Exact-SHA verification/release gate | P0 | COR-01, COR-07, SEC-06 | 21, 22 | R03, R06, R09 | `verification.py`, `core.py` (`verify`, `accept`) | mid-check commit, post-verify move, stale VERIFIED on restart, tampered evidence, missing hosted check all block | `ExactCheckpoint.*`, `Evidence.*`, `HostedGate.*` | `aa51810` | ✅ |
| MH2-R05 Core integration | P0 | SEC-04 | 11, 24 | R01–R04, R06–R09 | `core.py` | original 55 tests + new suites green | full suite 131/131 (final) | `aa51810`.. | ✅ |
| MH2-R06 Execution authorization/redaction | P0 | SEC-03, SEC-05, SEC-07, COR-11 | 9, 10, 25 | R00, R02 | `executor.py`, `config.py` | tampered manifest, planted executable, weakened script, dummy secret, orphan, no-network | `CommandManifest.*`, `Secrets.*`, crash test | `aa51810`, `2e6126e` | 🟡 network enforcement Linux-only |
| MH2-R07 Worktree and push protection | P0 | COR-06, SEC-03 | 12 | R00 | `gitops.py`, `executor.git_isolation` | cross-process worktree creation; wrong HEAD quarantined; command push blocked | `Races.*`, quarantine test, `PublishingIsolation.*` | `aa51810` | 🟡 agent push isolation cooperative; server-side protection is owner action O-02 |
| MH2-R08 Scheduler/recovery | P0 | COR-02, COR-06, COR-11 | 27 | R03, R05–R07 | `scheduler.py`, `core.reconcile/recover`, `util.process_start` | crash, PID reuse, lease expiry with live worker, orphan, provider outage, independent progress | `Leases.*`, `Progress.*`, crash test | `aa51810` | ✅ |
| MH2-R09 CI ruleset and evidence verifier | P0 | SEC-06, COR-10 | 23 | R00, R06 | `hosted_ci.py`, `ci.py`, `.github/workflows/test.yml` | missing/skipped/failed/pending/wrong-SHA/unknown rules block; narrow plan cannot certify | `HostedGate.*`, `ReleasePlan.*` | `aa51810`, `2e6126e`, workflow commit | ✅ (workflow verified by hosted run, see HOSTED_CI.md) |
| MH2-R10 Provider portability | P1 | — | 18, 19 | R03, R05, R08 | `adapters.py`, `context.py`, `report.continuation` | exhausted provider; fresh instance resumes from SQLite + worktree; continuation assignments | `ProviderContinuation.*`, `Continuation.*` | workflow/docs commit | ✅ mock; ⏳ real providers (O-04) |
| MH2-R11 CLI/dashboard/onboarding | P1 | — | 6, 28, 29, 30 | R04, R05, R09 | `cli.py`, `dashboard.py`, `report.py`, `discover.py`, docs | owner key flow, migrate, release, restore, quarantine; evidence on dashboard | CLI tests, `MigrationFromV1` | workflow/docs commit | ✅ |
| MH2-R12 Independent verification & pilot evidence | P0 | all | 32, 36 | all | `tests/test_adversarial_*`, `docs/remediation/INDEPENDENT_VERIFICATION.md` | independent agent re-runs and attacks; hosted 3-OS run at exact SHA | `INDEPENDENT_VERIFICATION.md`, `HOSTED_CI.md` | final | see those files |
| MH2-R13 Baselines/telemetry | P2 | — | 33 | R12 | `benchmarks/` | measured counts only | existing `benchmarks/compare.py` updated for signed trust | final | ✅ (no new metrics) |
| MH2-R14 Convenience | P2 | — | — | R12 | — | — | — | — | deferred (optional) |
| **MH2-R15 Incremental verification and evidence reuse** (owner correction 2026-12-29) | P0 | owner §2–§7 | 20, 21, 22, 23, 33 | R04, R09 | `harness/incremental.py`, `executor.key_parts`, `core.verify`, `cli reassess`, `benchmarks/incremental.py` | reuse unaffected evidence after a change; invalidate selectively with stated reasons; reuse across compatible commits; detect config/environment changes; resume interrupted verification without repeating checks; targeted reassessment packet; escalate on broad/unknown impact; refuse unsafe reuse; measured counts per verification | `tests/test_incremental.py` (8 tests); benchmark: 36 selected, 11 executed, 25 reused | final | ✅ |
| MH2-R16 Apply incremental policy to this assignment | P0 | owner §1, §5, §7 | 34 | R15 | `docs/remediation/EVIDENCE_LEDGER.md` | inventory of reusable evidence; findings classified; no unbounded review rounds; one hosted Tier-4 run at the final SHA | ledger | final | ✅ |

## Remaining blockers
None inside the authorized scope. Owner gates: O-01..O-05 in `DECISION_REGISTER.md`.
