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

On a usage limit the assignment and worktree are kept, the adapter rests for `cooldown_seconds`
(`harness agents reset <name>` to clear) and another adapter, or a manual session, takes over.
