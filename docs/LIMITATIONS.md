# Known limitations

## Unverified
- **Linux and macOS**: written to be portable; never run there (no WSL or Mac available). CI workflow provided
  but not yet executed.
- **Real agent CLIs** (Claude Code, Codex): the process adapter is tested with a fake CLI only.
- Launchers were run on Windows 11 (PowerShell 5.1 and cmd); `start-harness.bat` via cmd, not by double-click.
- Python versions other than 3.12.
- Cross-provider handoff is tested as two adapters and the manual route, not with two real models.

## Not built
- Pushing, pull requests, merging, deployment, reading hosted CI results or branch protection.
- Sandboxing, network enforcement.
- Automatic conflict resolution (the task blocks).
- Splitting an oversized task automatically; add continuation tasks to the plan.
- Parallel scheduler instances; cross-machine coordination (state is one local SQLite file; no network drives).
- Migration converter for master-harness `tasks.json`.
- Token or cost measurement, and any benchmark against master-harness.

## Security (see SECURITY_MODEL)
- Not a sandbox: approved tests run agent-written code with your user rights and network.
- Owner-only commands can be faked by a hostile local process; redaction is pattern-based.
- No independent security review yet.

## Specification gaps
Listed in ACCEPTANCE_TESTS.md.

## Behaviour to know
- Changing the plan needs `trust` again. A changed task is re-verified.
- Removing a task that has a live claim leaves it until the claim ends.
- Stale claims and finished worktrees accumulate until you recover or remove them.
- SCRIPT task failures block immediately (no retry); use `task retry`.
