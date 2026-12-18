# Handoff protocol (schema_version 1)

Get a pre-filled one with `harness handoff create <task>`. Required: `schema_version`, `project_id`, `task_id`,
`agent_id`, `assignment_generation`, `status` (`awaiting_verification`, `blocked`, or `review_complete`),
`repository`, `branch`, `base_sha`, `head_sha`, `changed_files`, `blockers`, `requires_human`. Informational:
`phase_id`, `worktree`, `contracts_changed`, `tests_executed`, `evidence_ids`, `known_limitations`,
`unresolved_defects`, `dependencies`, `recommended_next_tasks`, `required_human_decisions`,
`recovery_instructions`.

Rejected (and recorded, changing nothing) when: the agent no longer holds that generation; the claim expired;
repository, branch or base differ; `head_sha` is not the worktree tip or does not descend from the base; the
worktree is dirty; `changed_files` differs from git; a file is outside the scope; cited evidence does not exist
for this task at this commit; a reviewer changed anything.

`tests_executed` is recorded and never trusted. `recommended_next_tasks` starts nothing.
`requires_human: true` creates an approval that blocks acceptance.

`harness handoff validate <file>` checks without submitting; `submit` publishes.
