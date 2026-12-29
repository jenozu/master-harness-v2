# Plan schema (`.harness/plan.json`)

```json
{"phases": [{"id": "1", "name": "Core", "depends_on": []}],
 "tasks": [{"id": "API", "phase": "1", "type": "AGENT", "title": "Add the endpoint",
            "files": ["src/api/**", "tests/api/**"], "verify": ["test"],
            "depends_on": [{"task": "SCHEMA", "kind": "accepted"}]}]}
```

| Field | Notes |
|---|---|
| `id`, `phase`, `title`, `objective`, `scope`, `outputs` | identity and intent |
| `type` | `SCRIPT` (no AI), `AGENT`, `REVIEW` (read-only assignment), `HYBRID` (agent then scripts), `HUMAN` |
| `repository`, `repositories` | where it writes; extra checkouts for cross-repository checks |
| `files` | write scope, required for AGENT and HYBRID |
| `resources` | exclusive names (`port:8000`, `testdb`) |
| `depends_on` | string (= `verified`) or `{task, kind}` with kind `implemented`, `verified`, `accepted` |
| `verify` | command ids; required for SCRIPT |
| `review` / `critical` | needs a second, different agent to approve |
| `tier` | 1-4; 4 = final acceptance: exact commit, every mandatory check |
| `approvals` | operations needing the owner before acceptance, e.g. `publish` |
| `capabilities`, `complexity`, `sources`, `acceptance` | routing and packet content |
| `max_attempts`, `escalate_when`, `done_when` | retry policy and guidance text |

`harness validate` rejects cycles, unknown ids and commands, unscoped agent tasks, and agent tasks that nothing
would check. It reports file overlaps between unordered tasks; they run one after another.

A phase dependency makes every task in the phase wait for every task in the other. A HUMAN task satisfies no
dependency until the owner approves it.

## States
PLANNED → READY → CLAIMED → RUNNING → IMPLEMENTED → AWAITING_VERIFICATION → VERIFYING → VERIFIED →
(AWAITING_APPROVAL →) ACCEPTED → COMPLETED. Also BLOCKED, FAILED, INTERRUPTED, CANCELLED. Changing a task's
definition sends it back to PLANNED.

Spec §7 fields: `estimate` (free-form object, e.g. `{"minutes": 30, "context": "small"}`; stored and shown,
not used for scheduling), `continuation_of` (id of the task this one continues), `resource_class`,
`release: true` (a release checkpoint: needs the hosted CI gate, like `tier: 4`).

Revalidation transitions: VERIFIED or AWAITING_APPROVAL → AWAITING_VERIFICATION when the exact checkpoint no
longer matches its verification (orchestrator only).
