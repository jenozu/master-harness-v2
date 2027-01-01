# Original specification compliance matrix

Authoritative specification: `master-harness-v2.md` (unchanged). Candidate B's AC-01..AC-25 crosswalk is
mapped in the last column for traceability only; it is not a replacement for any clause.

**Status:** Met (implemented and demonstrated by an executed test) · Partial (implemented, with a stated gap) ·
Unverified (implemented, cannot be tested here) · Owner (needs an owner action or decision) · N/A.

**Owner amendment D.03 (platform scope).** The specification asks for Linux and macOS support alongside
Windows priority (§2, §5) and for testing "where available" (§31 phase 8). For V2.0 the owner requires Windows
and Linux and defers macOS support and verification to V2.1. The specification file is not edited.

| Spec clause | V2.0 | V2.1 |
|---|---|---|
| §2, §5: Windows | Mandatory, hosted gate | unchanged |
| §2, §5: Linux | Mandatory, hosted gate | unchanged |
| §2, §5, §31: macOS | **Deferred, not verified** | Support and mandatory verification |


| § | Requirement | Status | Evidence / gap | AC |
|---|---|---|---|---|
| 1 | Mission: reusable autonomous harness | Met | end-to-end demo, 100+ tests | — |
| 2 | Primary objectives | Met / Partial | see rows below; real providers unverified | — |
| 3 | Reference repository audit | Met | `docs/REFERENCE_AUDIT.md` (original at `9d52e9c`); converter for its `tasks.json` | AC-01 |
| 4 | Layers A–F separated | Met | `config` (A), `graph`/`discover` (B), `core`/`scheduler`/`verification` (C), `executor` (D), `adapters` (E), `report`/`dashboard`/`cli` (F) | — |
| 5 | Technology: Python stdlib, SQLite, git, no services | Met | one authorized dependency, `cryptography` (D.01); tested on 3.10 and 3.13 locally, 3.10 and 3.12 hosted | — |
| 6 | Initialization and discovery | Met | `init`, `discover --write` (executes nothing), `migrate` | AC-02 |
| 7 | Task planning fields incl. resource estimates, continuation | Partial | `estimate`, `continuation_of`, `resource_class` accepted and stored; estimates are not used for scheduling | AC-03 |
| 8 | SCRIPT / AGENT / REVIEW / HYBRID / HUMAN | Met | `tests/test_scheduling.py`, `test_end_to_end.py` | — |
| 9 | Command discovery, manifest, resource class, verification method, provenance | Met | `config.command_problems`, signed trust with resolved executables and script hashes | AC-08 |
| 10 | Deterministic local execution, evidence, cancellation | Met | `test_execution.py`, orphan handling, run digests | AC-09 |
| 11 | Multi-agent coordination, atomic claims, leases, fencing | Met | 20-process race, start-time fenced liveness, generation + session fencing | AC-04 |
| 12 | File ownership and conflict prevention | Met | scope/resource locks, cross-process worktree lock, quarantine | AC-05 |
| 13 | Integration coordination | Met | prerequisite merge, conflicts block; contracts | AC-05 |
| 14 | Persistent state, migrations, backup, import | Met | schema v2, rollback, `backup`/`restore`/`import`, normalized model | AC-06 |
| 15 | Task state machine with actor authorization | Met | `state.py`; owner transitions need signatures | AC-07 |
| 16 | Structured handoffs, all fields | Met | typed schema; `Handoffs.*` | AC-11 |
| 17 | Autonomous phase progression | Met | `Scheduler.run`; E2E demo with no owner prompts except real decisions | AC-13 |
| 18 | Fresh sessions, context budgets, continuation assignments | Met / Unverified | packets with budgets; `status: "continue"` (`Continuation` test); real session launch only via configured CLIs (not run here) | AC-24 |
| 19 | Provider-independent adapters (Claude, Codex, compatible CLI, manual, mock) | Met (mock/manual/fake CLI) / Unverified (real Claude Code, Codex) | `ProviderContinuation.*`; presets documented, never activated | AC-12 |
| 20 | AI usage optimization, usage limits | Met | deterministic work never dispatched to AI; cooldown; no polling of models | AC-19 |
| 21 | Verification tiers and independent review | Met | tiers 1–4, independent reviewer ≠ author, exact-SHA records | AC-14 |
| 22 | Evidence integrity and reuse | Met | `EvidenceValidator`, digests, conservative keys | AC-09 |
| 23 | GitHub Actions optimization; required checks honored | Met / Owner | release plan, hosted gate; branch protection setting is an owner action | AC-14, AC-25 |
| 24 | Human approval queue and policy | Met | signed decisions with every required attribute, batching, reuse, preauthorization in trusted config | AC-15 |
| 25 | Security and secrets (release restricted to cooperative trusted workflows until IM.07) | Partial | enforced controls in `docs/SECURITY_MODEL.md`; no OS sandbox for same-user agents (documented) | AC-16 |
| 26 | Multi-repository projects and contracts | Met | cross-repo worktrees, `contracts.py`, `Contracts.*` | AC-21 |
| 27 | Recovery and interruption | Met | crash, orphan, usage limit, PID reuse, quarantine, restore tests | AC-06 |
| 28 | CLI with exit codes, dry run, doctor | Met | `test_exit_codes_and_owner_gates`; new commands `owner`, `migrate`, `release`, `restore`, `quarantine` | AC-17 |
| 29 | Loopback dashboard incl. verification evidence | Met | `test_dashboard_is_loopback_and_escaped`; evidence, release gate and quarantine tables added | AC-18 |
| 30 | Required documentation | Met | `docs/` (see README index) | AC-22 |
| 31 | Implementation phases 0–8 | Met / Owner | phase 8 "pilot with real agents" is owner-initiated | — |
| 32 | Mandatory acceptance tests | Met | `docs/ACCEPTANCE_TESTS.md` (every bullet mapped to an executed test) | AC-20 |
| 33 | Performance and measurement, no invented savings | Partial | `harness metrics`, `benchmarks/compare.py` measure counts and wall time; no token/cost figures by design | AC-19 |
| 34 | Self-hosted development workflow | Partial | durable checklist, exact checkpoints, independent verifier agent; the harness's own engine runs this repo's test suite via `.harness/` (SCRIPT task), not the whole remediation | — |
| 35 | Project boundaries | Met | original repo, other branches, settings untouched | AC-25 |
| 36 | Definition of completion 1–14 | Met except 9 (real Claude↔GPT unverified) | see `ACCEPTANCE_TESTS.md` §36 | — |
| 37 | Final deliverables | Met | `docs/remediation/README.md` index | — |
| 38 | Begin now | N/A | — | — |
