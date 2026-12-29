# Approval policy

Routine work needs no approval: reading, worktrees, implementation, approved commands, commits on task
branches, phase progression.

The owner decides, with a **signature from the owner key** (see SECURITY_MODEL):
- what may run at all (`harness trust` signs the configuration, manifest, plan, resolved executables and
  pinned script hashes);
- HUMAN tasks;
- any operation listed in a task's `approvals`;
- `protected-change`: a candidate that edits `.harness/**`, `.github/**`, a pinned verification script or a
  path in `security.protected_paths`;
- `run-command`: a manifest command with `network: true` or `requires_credentials: true`;
- decisions an agent raises with `requires_human`;
- `task retry`, `import`, `restore`, `quarantine resolve`, owner-key rotation.

The harness performs no push, merge, deploy or external write. An approval marks the task accepted; you (or a
step you authorised) do the outward action.

## Commands
`harness owner init` once per machine (creates the encrypted owner key; the passphrase is never stored).
`harness approvals list | show <id> | approve <id> | deny <id>` (`--expires-in seconds`).
`harness approvals approve --task <task>` decides every pending approval of one task with a single unlock
(each decision is still signed separately).

Each decision records and signs: operation, scope, target, **exact checkpoint** (commit), reason,
restrictions, expiry, decision, trust hash and the approver's key fingerprint. It covers that commit only; a
new commit needs a new decision. Existing valid approvals are reused, never asked again. Denial blocks the
task.

## Preauthorization
```json
"approvals": {"preauthorized": [
  {"operation": "publish", "target": "DOC*", "expires_at": "2027-01-01T00:00:00+00:00"},
  {"operation": "run-command", "target": "integration-tests"}
]}
```
then `harness trust`. A preauthorization only counts while the configuration that contains it is trusted, so
an agent cannot add one by editing `project.json`. An entry may also carry `checkpoint` to bind it to one
commit.

Owner commands read the passphrase from the terminal only; they refuse when stdin is not a terminal and when
`HARNESS_AGENT_ID` is set.
