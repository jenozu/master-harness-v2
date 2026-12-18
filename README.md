# master-harness-v2

Coordinates AI coding agents and deterministic local execution across a software project. AI reasons;
ordinary code schedules, claims, runs checks, records evidence and decides what counts as done.

Python 3.10+ and Git. No dependencies, no API keys, no server, no administrator rights.

## Quick start (Windows)

```powershell
python -m pip install -e .            # optional; the launchers work without it
.\harness.ps1 init -C C:\path\to\project
.\harness.ps1 discover --write -C C:\path\to\project
# edit .harness\commands.json and plan.json
.\harness.ps1 validate -C C:\path\to\project
.\harness.ps1 trust -C C:\path\to\project     # you review and authorise, in your own terminal
.\Start-Harness.ps1 -Project C:\path\to\project
```

Linux/macOS: `./harness.sh <command>` (unverified there, see `docs/LIMITATIONS.md`).

**Resume or recover, one command:** `.\Resume-Harness.ps1 -Project <dir>` or double-click `start-harness.bat`.

## See it work

```
python examples/demo/run_demo.py
python -m unittest discover -s tests
```

## Documentation

[Getting started](docs/GETTING_STARTED.md) · [Windows](docs/WINDOWS_SETUP.md) ·
[Configuration](docs/PROJECT_CONFIGURATION.md) · [Tasks](docs/TASK_SCHEMA.md) ·
[Agents](docs/AGENT_PROTOCOL.md) · [Handoffs](docs/HANDOFF_PROTOCOL.md) ·
[Adapters](docs/PROVIDER_ADAPTERS.md) · [Local execution](docs/LOCAL_EXECUTION.md) ·
[Concurrency](docs/CONCURRENCY_AND_LOCKING.md) · [Approvals](docs/APPROVAL_POLICY.md) ·
[Recovery](docs/RECOVERY.md) · [CI](docs/CI_OPTIMIZATION.md) · [Security](docs/SECURITY_MODEL.md) ·
[Limitations](docs/LIMITATIONS.md) · [Acceptance tests](docs/ACCEPTANCE_TESTS.md) ·
[Migration](docs/MIGRATION_FROM_MASTER_HARNESS.md) · [Comparison](docs/COMPARISON.md) · [Architecture](ARCHITECTURE.md)
