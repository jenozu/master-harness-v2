# master-harness-v2

Coordinates AI coding agents and deterministic local execution across a software project. AI reasons;
ordinary code schedules, claims, runs checks, records evidence and decides what counts as done.

Python 3.10+, Git and one Python package, `cryptography` (installed with the harness). No API keys, no
server, no administrator rights for the harness itself.

**Supported in V2.0: Windows and Linux.** macOS is not verified; macOS support is deferred to V2.1.

## Quick start (Windows)

First-time setup, step by step: [docs/WINDOWS_SETUP.md](docs/WINDOWS_SETUP.md).

```powershell
python -m pip install -e .                   # required: installs the harness and cryptography
.\harness.ps1 owner init                     # once per machine: your encrypted signing key
.\harness.ps1 init -C C:\path\to\project
.\harness.ps1 discover --write -C C:\path\to\project
# edit .harness\commands.json and plan.json
.\harness.ps1 validate -C C:\path\to\project
.\harness.ps1 trust -C C:\path\to\project     # you review and sign with your passphrase
.\Start-Harness.ps1 -Project C:\path\to\project
```

Linux: `python3 -m pip install -e .` (in a virtual environment), then `sh harness.sh <command>`. From the original master-harness: `harness migrate tasks.json`.

**Resume or recover, one command:** `.\Resume-Harness.ps1 -Project <dir>` or double-click `start-harness.bat` (see the note in [Windows setup](docs/WINDOWS_SETUP.md)).

## See it work

```
python examples/demo/run_demo.py
python -m unittest discover -s tests
```

## Status
Remediation of the independent audit is recorded in [docs/remediation](docs/remediation/README.md): checklist,
finding-by-finding evidence, specification compliance, Candidate B decisions and reassessment instructions.
**Not accepted:** only the owner grants acceptance.

## Documentation

[Getting started](docs/GETTING_STARTED.md) · [Windows](docs/WINDOWS_SETUP.md) ·
[Configuration](docs/PROJECT_CONFIGURATION.md) · [Tasks](docs/TASK_SCHEMA.md) ·
[Agents](docs/AGENT_PROTOCOL.md) · [Handoffs](docs/HANDOFF_PROTOCOL.md) ·
[Adapters](docs/PROVIDER_ADAPTERS.md) · [Local execution](docs/LOCAL_EXECUTION.md) ·
[Concurrency](docs/CONCURRENCY_AND_LOCKING.md) · [Approvals](docs/APPROVAL_POLICY.md) ·
[Recovery](docs/RECOVERY.md) · [CI](docs/CI_OPTIMIZATION.md) · [Security](docs/SECURITY_MODEL.md) ·
[Limitations](docs/LIMITATIONS.md) · [Acceptance tests](docs/ACCEPTANCE_TESTS.md) ·
[Migration](docs/MIGRATION_FROM_MASTER_HARNESS.md) · [Comparison](docs/COMPARISON.md) · [Architecture](ARCHITECTURE.md)
