# Master Harness V2

Master Harness V2 is a persistent, provider-independent software-development orchestration harness. It uses AI for reasoning and deterministic Python/SQLite/Git tooling for execution, coordination, validation, recovery, evidence, and recordkeeping.

## Quick start on Windows

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
.\Start-Harness.ps1
python -m pytest -q
```

The CLI can also be run without installation:

```powershell
python -m harness.cli --root . init --name demo
python -m harness.cli --root . discover
python -m harness.cli --root . status
python -m harness.cli --root . doctor
```

## Current baseline

The authoritative requirements and acceptance criteria are in [`MASTER_SPECIFICATION.md`](MASTER_SPECIFICATION.md). The deterministic foundation currently includes SQLite state, WAL transactions, task dependencies, atomic claims, leases/fencing generations, expiry recovery, approved command execution, timeout and evidence capture, structured handoff validation, a mock adapter, scheduler readiness, CLI status/recovery/export, and Windows launchers.

The original reference audit remains explicitly limited until the public reference repository can be retrieved through an authorized GitHub integration. No reference SHA or behavior is fabricated.

## Safety model

Repository-discovered commands are proposals only. Commands must be registered and approved before execution. Subprocesses use argument vectors and `shell=False`; evidence is stored locally; task claims are transactional; stale generations cannot publish authoritative results; and remote publication, credentials, production access, destructive actions, and protected merges remain approval-gated.

## Project documentation

- [`MASTER_SPECIFICATION.md`](MASTER_SPECIFICATION.md) — versioned requirements, decisions, traceability, and acceptance catalog.
- [`docs/GETTING_STARTED.md`](docs/GETTING_STARTED.md) — onboarding workflow.
- [`docs/LOCAL_EXECUTION.md`](docs/LOCAL_EXECUTION.md) — command registration and evidence.
- [`docs/CONCURRENCY_AND_LOCKING.md`](docs/CONCURRENCY_AND_LOCKING.md) — claims, leases, scopes, and worktrees.
- [`docs/ACCEPTANCE_TESTS.md`](docs/ACCEPTANCE_TESTS.md) — verification plan.
- [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md) — verified limitations and unverified capabilities.
