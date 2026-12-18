# Approval policy

Routine work needs no approval: reading, worktrees, implementation, approved commands, commits on task
branches, phase progression.

The owner decides:
- what may run at all (`harness trust`);
- HUMAN tasks;
- any operation listed in a task's `approvals`;
- decisions an agent raises with `requires_human`.

The harness performs no push, merge, deploy or external call. An approval marks the task accepted; you (or a
step you authorised) do the outward action.

`harness approvals list | show <id> | approve <id> | deny <id>` (`--approver`, `--expires-in seconds`).
Each records operation, scope, target, checkpoint, reason, expiry and approver. It covers that commit only.
Denial blocks the task. To preauthorise: `"approvals": {"preauthorized": [{"operation": "publish",
"target": "DOC*", "expires_at": "2027-01-01T00:00:00+00:00"}]}`, then `trust`.

`trust`, `approve`, `deny` and `import` need typed confirmation in a terminal and refuse agent sessions.
This stops accidents and honest agents, not a hostile process with your account (see SECURITY_MODEL).
