# Agent protocol (Claude, GPT, Codex or any other)

1. Claim: `harness task claim <task> --agent claude-1`. Prints the worktree and the packet.
2. Read the packet: objective, scope, starting commit, checks, safety rules, a handoff template.
3. Work only in that worktree, only in scope. Commit. Never push or merge.
4. Long task: `harness task renew <task> --agent claude-1` before the lease ends.
5. Finish with one of:
   - `harness task complete <task> --agent claude-1` (builds the handoff from git), or
   - write the handoff to `<worktree>/.harness/outbox.json`, then anyone runs `harness start`.
6. Task too big for one session: commit progress and hand off with `"status": "continue"` and
   `recovery_instructions`; the next session (any provider) continues in the same worktree.
7. Stop early: `harness task release` (work kept) or `harness task fail --reason "..."`.

Reviewers claim the same way once checks pass, change nothing, and use `--verdict approve|reject`.

Agents cannot approve, trust or retry: those need the owner key's passphrase. Process adapters also set
`HARNESS_AGENT_ID`, `HARNESS_SESSION_ID` and `HARNESS_ASSIGNMENT_GENERATION`; the handoff's `session_id` must
match the claim.

## Switch an assignment from Claude to GPT (or back)
1. Stop the first session.
2. `harness task release <task> --agent claude-1` — or, after a crash or usage limit,
   `harness recover <task> --confirm-stopped`.
3. `harness task claim <task> --agent gpt-1`. Same worktree and branch, uncommitted work included, new
   generation. The packet is self-contained; no chat history is needed. The old agent can no longer publish.
