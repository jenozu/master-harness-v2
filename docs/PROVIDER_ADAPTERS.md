# Provider adapters

Interface (`harness/adapters.py`): `capabilities`, `supports`, `available`, `submit` → session id and pid,
`status`, `cancel`, `retrieve_handoff`, `classify_error` (usage limit or error).

| Kind | Level | Status |
|---|---|---|
| `manual` | a person opens a session and gives it the packet | tested; always available as fallback |
| `mock` | deterministic stand-in | tested |
| `process` | runs a CLI headlessly, packet on stdin | tested with a fake CLI only |

```json
"adapters": {"claude": {"type": "process", "argv": ["claude", "-p", "--permission-mode", "acceptEdits"],
                        "timeout_seconds": 1800, "cooldown_seconds": 3600,
                        "usage_limit_pattern": "(?i)usage limit", "env_passthrough": [], "capabilities": null}}
```

**Unverified:** no real Claude, Codex or other agent CLI has been run through `process`. The example argv lines
follow their documented headless modes; check `--help`, decide which permissions you grant, and try one small
task first. It uses your existing sign-in or subscription; no API key is required or read unless you pass it.
The harness never scrapes a consumer interface.

## Presets
`harness.adapters.PRESETS` holds starting points for `claude-code` (`claude -p --output-format text`) and
`codex` (`codex exec -`). Nothing runs unless you copy one into `project.json` and trust it; check the argv
against your installed CLI version first. The harness never activates a real provider on its own and never
calls a paid API.

## What an agent process gets
A reduced environment (no credentials unless listed in `env_passthrough`), `HARNESS_AGENT_ID`,
`HARNESS_SESSION_ID`, `HARNESS_ASSIGNMENT_GENERATION`, and git push/credential isolation (set
`"git_isolation": false` to opt out). The isolation is cooperative: an agent controls its own subprocesses.
Its output is written to `.harness/runs/agent-<task>-g<generation>.log` through the redacting writer.

## Switching providers mid-task
Everything needed is persisted: the claim history, the worktree (with uncommitted work), accepted handoffs and
continuation notes. A different adapter (or a manual session in another product) claims the task and gets a
packet built from that state alone. Tested with two mock providers in separate harness instances
(`test_claude_exhausted_then_codex_resumes_from_persisted_state_alone`); not with two real models.

On a usage limit the assignment and worktree are kept, the adapter rests for `cooldown_seconds`
(`harness agents reset <name>` to clear) and another adapter, or a manual session, takes over.
