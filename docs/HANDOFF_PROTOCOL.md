# Handoff protocol

Handoffs are versioned JSON records containing project, phase, task, agent, assignment generation, checkpoints, repository/branch/worktree, changed files/contracts, tests, evidence, blockers, next tasks, and recovery instructions. Validation checks required fields, project/task identity, generation freshness, evidence references, and relative changed-file paths.

A recommendation is not permission to execute a task. A stale generation cannot publish an authoritative result.
