# Project configuration

All in `<project>/.harness/`. Changing any of the three files requires `harness trust` again.

## project.json
| Key | Meaning |
|---|---|
| `schema_version` | 1 |
| `project_id`, `objective` | identity |
| `repositories` | `{name: {path, baseline}}`; paths relative to the project. First is the default |
| `instructions` | files included (within budget) in agent packets |
| `limits` | `max_agents` 3, `max_commands` 4, `lease_seconds` 3600, `max_attempts` 2, `max_assignments` 200, `context_chars` 12000, `log_bytes` 5000000 |
| `shared_resources` | `{name: [globs]}`; any task touching them holds the name exclusively |
| `components` | `{name: {paths, depends_on, checks, integration_checks, repository}}` for impact planning |
| `ci` | `docs_paths`, `docs_checks`, `broad_paths`, `always_checks`, `required_hosted_checks`, `local_equivalent` |
| `approvals.preauthorized` | `[{operation, target, expires_at}]`; `target` is a task-id glob |
| `adapters`, `routing` | see PROVIDER_ADAPTERS; `routing` maps a task's `complexity` to adapter names |

## commands.json
`{"commands": {id: {...}}}`

`argv` (required list; no shells, no inline code), `purpose`, `cwd`, `timeout` (600), `expect` ([0]), `env`,
`env_passthrough`, `network`, `modifies_files`, `requires_credentials`, `resources` (exclusive names),
`outputs`, `inputs` (globs that bound evidence reuse), `pinned_files` (scripts that must match the control
copy), `retries` (only timeouts and infrastructure errors), `infra_exit_codes`, `tier`, `mandatory` (true),
`platforms`, `repository`, `scope`.

`network`, `scope`, `outputs` and `tier` are declarations shown at trust time; they are not enforced.

## Examples
`examples/`: `python-app`, `node-app`, `multi-repo`, `adopt-existing`, `manual-handoff`, `autonomous`.
