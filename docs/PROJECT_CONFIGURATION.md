# Project configuration

All in `<project>/.harness/`. Changing any of the three files requires `harness trust` again.

## project.json
| Key | Meaning |
|---|---|
| `schema_version` | 1 |
| `project_id`, `objective` | identity |
| `repositories` | `{name: {path, baseline}}`; paths relative to the project. First is the default |
| `instructions` | files included (within budget) in agent packets |
| `limits` | `max_agents` 3, `max_commands` 4, `lease_seconds` 3600, `max_attempts` 2, `max_assignments` 200, `context_chars` 12000, `log_bytes` 5000000, `max_continuations` 5 |
| `shared_resources` | `{name: [globs]}`; any task touching them holds the name exclusively |
| `components` | `{name: {paths, depends_on, checks, integration_checks, repository}}` for impact planning |
| `ci` | `docs_paths`, `docs_checks`, `broad_paths`, `always_checks`, `required_hosted_checks`, `local_equivalent` (planner only; never replaces a hosted check at release), `hosted_source` (`{"type": "github", "repository": "owner/name", "branch": "main"}` or `{"type": "file", "path": "..."}`), `require_branch_rules` (unknown rules block release), `poll_seconds` (600) |
| `security` | `network_isolation` (`best-effort` default, `required`, `off`), `isolate_home` (false), `protected_paths` (added to `.harness/**`, `.github/**`, `harness.json`, `**/.gitattributes`) |
| `contracts` | `{name: {provider: {repository, file}, consumers: {repo: file}, match: exact|major}}`; version files are JSON with `version` or plain text |
| `approvals.preauthorized` | `[{operation, target, expires_at, checkpoint}]`; `target` is a task-id glob; counts only while trusted |
| `adapters`, `routing` | see PROVIDER_ADAPTERS; `routing` maps a task's `complexity` to adapter names |

## commands.json
`{"commands": {id: {...}}}`

`argv` (required list; no shells, no inline code), `purpose`, `cwd`, `timeout` (600), `expect` ([0]), `env`,
`env_passthrough`, `network`, `modifies_files`, `requires_credentials`, `resources` (exclusive names),
`outputs`, `inputs` (globs that narrow evidence reuse, only with a `components` map listing the command), `pinned_files` (scripts that must match the control
copy), `retries` (only timeouts and infrastructure errors), `infra_exit_codes`, `tier`, `mandatory` (true),
`platforms`, `repository`, `scope`, `resource_class` (`local`, `cpu-heavy`, `memory-heavy`, `exclusive`,
`network`, `browser`, `database`), `verification_method` (`exit_code`), `pin_scripts` (true: the script a
command runs is pinned by hash at trust time), `safe_path` (true: Python scripts run without their own
folder first on `sys.path`; set false for scripts that import siblings, such as `manage.py`).

Enforced: argv rules (no shells, inline code, downloaders without `network`, publishing git subcommands,
loader variables in `env`/`env_passthrough`), the resolved executable, pinned scripts, `run-command`
authorization for `network`/`requires_credentials`, and `network: false` where a Linux network namespace is
available. `scope`, `outputs`, `resource_class` and `tier` are declarations shown at trust time.

## Examples
`examples/`: `python-app`, `node-app`, `multi-repo`, `adopt-existing`, `manual-handoff`, `autonomous`.
