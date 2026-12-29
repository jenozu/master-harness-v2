# Handoff protocol (schema_version 1)

Get a pre-filled one with `harness handoff create <task>`. **Every field is required and typed** (remediation
COR-03):

| Field | Type | Field | Type |
|---|---|---|---|
| `schema_version` | int (1) | `changed_files` | list |
| `project_id` | str | `contracts_changed` | list |
| `phase_id` | str | `tests_executed` | list |
| `task_id` | str | `evidence_ids` | list |
| `agent_id` | str | `known_limitations` | list |
| `session_id` | str | `unresolved_defects` | list |
| `assignment_generation` | int | `dependencies` | list |
| `status` | str | `blockers` | list |
| `repository` | str | `recommended_next_tasks` | list |
| `branch` | str | `required_human_decisions` | list |
| `worktree` | str | `requires_human` | bool |
| `base_sha` | str | `recovery_instructions` | str |
| `head_sha` | str | | |

`status`: `awaiting_verification`, `blocked`, `continue` (see below) or, for reviews, `review_complete` with
`verdict` `approve|reject` and `findings`.

Rejected (recorded, changing nothing) when: a field is missing or has the wrong type; the agent, session or
generation is not the live claim; the claim expired; phase, worktree, repository, branch or base differ;
`head_sha` is not the worktree tip or does not descend from the base; the worktree is dirty; `changed_files`
differs from git; a file is outside the scope; a cited evidence id is not a PASSED, untampered run of this
task with intact logs at exactly `head_sha`; a reviewer changed anything.

## Continuation (`status: "continue"`)
When a task is too large for one session, commit the progress and hand off with `status: "continue"` and
`recovery_instructions` describing the next step. The commits are validated (scope, git), the task returns
to READY without spending a retry, and the next assignment (any provider) reuses the same worktree and gets
the instructions in its packet. A continuation without new commits is refused (no "planning-only"
progress). `limits.max_continuations` (5) bounds it.

`tests_executed` is recorded and never trusted. `recommended_next_tasks` starts nothing.
`requires_human: true` creates an approval that blocks acceptance. Stored handoffs are redacted.

`harness handoff validate <file>` checks without submitting; `submit` publishes.
