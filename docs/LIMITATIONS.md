# Known limitations

## Unverified (cannot be tested in the environments available)
- **Real agent CLIs** (Claude Code, Codex): the process adapter is tested with fake CLIs; presets are
  documented, never run. Cross-provider continuation is tested with two mock providers in separate harness
  instances, not with two real models. Owner action O-04.
- **Launchers by double-click** and real-user Windows workflows: the unit suite runs on hosted
  `windows-latest`; `.bat`/`.ps1` launchers were last run by hand on Windows 11 before remediation.
- Python versions: 3.10 and 3.13 run locally (Linux), 3.12 on hosted Windows/Linux, 3.10 on hosted Linux.
- **macOS** is not verified and not supported in V2.0 (owner decision D.03, deferred to V2.1).
- `network: false` enforcement was executed only on a Linux host that allows user namespaces; hosted runners
  that restrict them skip that test.
- The GitHub hosted-CI source is exercised against the live API for this repository's own pull request
  (`HOSTED_CI.md`); branch-rules reading needs permissions this session may not have, so "unknown rules"
  handling is tested with fixtures.

## Residual risk (by design or OS limits; see SECURITY_MODEL)
- Agents and commands run as your OS user. A hostile same-user process can rewrite `state.db`, harness files or
  the bound owner public key; signatures, digests and the event chain make careless tampering detectable, not
  impossible. Use a separate OS account for untrusted agents (owner decision O-01).
- Agent-side git isolation is cooperative; server-side branch protection is the enforcement (O-02).
- No network enforcement outside Linux; Windows grandchild processes of a check can outlive a crash.
- Owner signing uses the `cryptography` library (Ed25519, D.01). The harness's own protocol (payloads, binding,
  handover) has not been reviewed by a cryptographer.
- V2.0 is a restricted release (D.02): see `docs/RELEASE_V2_0_RESTRICTIONS.md`.
- Redaction is pattern- and value-based.

## Not built (outside scope or deliberately absent)
- Pushing, pull requests, merging, deployment: the harness reads hosted results but never writes remotely.
- Automatic conflict resolution (the task blocks and names the files).
- Parallel scheduler instances and cross-machine coordination (one local SQLite file; no network drives).
- Token or cost measurement (spec §33 forbids invented figures).
- Using `estimate` for scheduling decisions.

## Behaviour to know
- The scheduler keeps waiting while automated workers run (bounded by each adapter's `timeout_seconds`);
  `harness start --max-seconds N` stops earlier and reports a `budget` outcome with claims kept for `resume`.
- `pause --cancel-running` stops and reaps the workers this scheduler started; if termination cannot be
  confirmed the claim stays stale. Windows: `taskkill /T` is used and descendant termination is best effort.
- Commands that declare `resources` are serialised across tasks and processes; contention waits up to
  `limits.resource_wait_seconds` (600) and then defers without counting as a failure.
- Changing the plan, a command, the program a command resolves to, or a script a command runs needs
  `harness trust` again.
- A candidate that changes protected files (`.harness/**`, `.github/**`, pinned scripts) waits for a signed
  `protected-change` approval.
- Removing a task that has a live claim leaves it until the claim ends.
- Each verification creates a fresh checkout under `<project>.worktrees/<id>/_verify/`; like task worktrees,
  they are never deleted by the harness (remove them with `git worktree remove` when you no longer need them).
- Stale claims, quarantined worktrees and finished worktrees accumulate until you recover, resolve or remove
  them; the harness never deletes work.
- SCRIPT task failures block immediately (no retry); use `task retry`.
- A check that starts background daemons has them killed when it finishes.
