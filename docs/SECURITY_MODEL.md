# Security model

This file separates three kinds of claim. **Enforced** means the harness refuses the action whatever an
agent does through the harness, and a test proves it. **Cooperative** means it holds for a well-behaved
agent or stops accidents, but a hostile process running as your own OS user can get around it.
**Not protected** is listed so nobody relies on it.

> **Release scope (owner decision D.02 / IM.07): V2.0 is a restricted release for trusted, cooperative agents
> on controlled, low-risk projects.** No controller/worker isolation is configured, so don't run untrusted
> agents or code with these controls as the boundary. Hardened isolation is the mandatory V2.1 milestone. See
> `docs/RELEASE_V2_0_RESTRICTIONS.md`.

The single most important fact: agents and the commands they write run **as your OS user**. No user-space
program can fully protect itself from another program with the same rights. The controls below raise the
cost of abuse and make it detectable; the real boundary for untrusted agents is a separate OS account, VM or
container plus server-side branch protection (see "Recommended deployment").

## Owner authorization (remediation SEC-04, SEC-02, SEC-01)

| Control | Kind | Test |
|---|---|---|
| Trust of `project.json`, `commands.json`, `plan.json` is an Ed25519 signature (`cryptography` library) by the owner key over the config hash, every command definition, its resolved executable and the hash of each script it runs | Enforced | `test_adversarial_security.OwnerAuthorization` |
| Approval decisions are signed over approval id, task, operation, scope, target, **exact checkpoint**, restrictions, decision, expiry and trust hash. A row edited to `approved`, an intruder's signature, or the owner's signature for another checkpoint does not authorize | Enforced | `test_forged_or_transplanted_approval_rows_do_not_authorize`, `test_approvals_bind_to_checkpoint_and_expire` |
| Preauthorizations count only inside the signed configuration; no wildcard checkpoint for recorded approvals | Enforced | `test_preauthorization_only_counts_inside_the_signed_configuration` |
| Owner-only library calls (`trust`, `decide`, `retry`) need an unlocked `Signer`; a name string or another key is refused | Enforced | `test_agent_cannot_approve_retry_or_trust_even_without_env_marker` |
| The owner key is stored as passphrase-encrypted PKCS#8 (`cryptography` `BestAvailableEncryption`, key format 2; format-1 keys can only sign a handover), file mode 0600 on POSIX, and unlocked only by a passphrase read from the terminal (`getpass`), never from env, arguments or a pipe | Enforced against a process without the passphrase | `test_owner_key_file_is_sealed`, CLI tests |
| `HARNESS_AGENT_ID` refusal | Cooperative (convenience) | — |
| The project binds the first owner key (trust on first use, recorded in the event chain); rotation needs the outgoing key's signature | Enforced for rotation via the harness; see residual risk | `test_trust_needs_the_owner_key_and_cannot_be_forged` |

The signature primitive is Ed25519, and key storage is encrypted PKCS#8, both from the maintained `cryptography`
library (owner decision D.01; `docs/OWNER_KEY_MIGRATION.md`). The retired stdlib RSA-FDH format authorizes
nothing. The library supplies the primitives; the protocol around them is the harness's own. It protects
against an agent that cannot read your passphrase. It does not protect against a process that can rewrite
`state.db` *and* replace the bound public key there; that requires your OS user's write access and is
detectable (the key fingerprint is shown by `harness owner show`, `doctor`, `trust` and recorded in events).

## Command execution (SEC-03, SEC-07)

| Control | Kind | Test |
|---|---|---|
| Only manifest commands run; no shell, no inline code (`-c`, `-e`, `eval`, including `{python} -c`) | Enforced | `test_indirect_execution_routes_are_refused` |
| Indirect execution refused at validation: shells and wrappers, `npx`/`uvx`/`curl`-style downloaders without `network: true`, git except read-only subcommands, `-c` git config overrides, loader variables (`LD_*`, `DYLD_*`, `PYTHONPATH`, `NODE_OPTIONS`, `GIT_*`, `SSH_*`, `PATH`…) in `env` or `env_passthrough` | Enforced | same |
| The executable a command resolves to must equal the one recorded at trust time; PATH loses empty, relative and project/worktree entries | Enforced | `test_a_planted_executable_is_not_run`, `test_relative_and_project_path_entries_are_ignored` |
| Script files a command runs are pinned by content hash at trust time: a relative program path, an interpreter's script argument after any options (including value options such as `-W`, `-X`), versioned interpreters (`python3.13`), extension-less scripts, preload files (`node --require x.js`), and `-m module` when the module is a repository file. A candidate that edits them cannot run them | Enforced for the command's own entry files | `test_a_candidate_cannot_pass_by_weakening_its_verification_script`, `test_d3_pinning_covers_options_versions_modules_preloads` |
| Python script commands (`<any python> [options] script.py`) run in safe-path mode — `-P` for Python ≥ 3.11, `-I` for 3.10 (the interpreter's version is probed), plus `PYTHONSAFEPATH=1` — so a committed `pathlib.py` beside the script cannot replace an imported module. `"safe_path": false` turns it off for scripts that import their own siblings (Django `manage.py`, `runtests.py`); that choice is visible at trust | Enforced for script-form Python commands unless opted out | `test_d4_...`, `test_d4_safe_path_follows_the_script_form_and_can_be_turned_off` |
| `python -m module` puts the working directory first on `sys.path`; a candidate can shadow modules a `-m` runner imports. That is the candidate's own code under test | Residual by design | — |
| **Not pinned:** modules a pinned script imports from the repository, and code run by test runners (`-m unittest`, `pytest`, `npm test`) — that is the candidate's own code under test. Put trusted helpers under `security.protected_paths` so changing them needs a `protected-change` approval | Residual | — |
| A candidate that changes protected paths (`.harness/**`, `.github/**`, pinned scripts, plus `security.protected_paths`) needs a signed `protected-change` approval before acceptance, however green its tests | Enforced | `test_changing_protected_files_needs_the_owner` |
| Commands with `network: true` or `requires_credentials: true` run only with a `run-command` authorization for that command id | Enforced | `test_network_or_credential_commands_need_explicit_authorization` |
| A `network: false` command can still reach host services through filesystem Unix sockets (the namespace isolates the network, not the filesystem). Ambient capabilities used to bring up the private loopback are cleared before exec; a command started by root is still root inside the namespace | Residual | round-2 verifier `n_netns_probe.py` |
| `network: false` runs inside a Linux network namespace when the kernel allows unprivileged namespaces; the run record says `network_enforced: true/false`. `security.network_isolation: "required"` refuses to run when it is unavailable | Enforced on supporting Linux; **recorded but not enforced** on Windows, macOS and Linux hosts that restrict user namespaces | `test_network_false_is_enforced_where_the_kernel_allows` (skips where unavailable) |
| Git run by a command (and git started by its scripts, which inherit the environment) cannot use credential helpers, askpass, ssh or signing programs, so it **cannot authenticate to a remote host**; ordinary `git push` to any URL is also rewritten to an unusable scheme (empty `pushInsteadOf` prefix) | Enforced against inherited-environment git | `test_a_command_cannot_push_to_any_branch`, `test_d5_relative_push_urls_are_rewritten_too`, `test_a_command_cannot_sign_with_the_owners_key` |
| Writes into **local** repositories by other routes (`git send-pack`, an explicit `pushurl`, fetching from the target side, bundles) | **Not prevented** — same-OS-user filesystem access; the target's `.git` is writable anyway. Remote protected branches stay protected by the missing credentials and server-side branch protection | round-2 verifier `v_d5_push_routes.py` |
| Code that deliberately rewrites its own environment (e.g. an agent-written test that clears `GIT_CONFIG_*` and calls git by absolute path) can push with your normal git configuration | **Cooperative / residual** — same-OS-user code. Server-side branch protection (O-02) and a separate OS account without credentials (O-01) are the enforcement | reproduced by the independent verifier (r13) |
| `security.isolate_home: true` gives commands without `requires_credentials` a scratch HOME | Enforced when enabled (off by default because many toolchains cache in HOME) | — |
| Leftover process groups of a finished command are killed; a group that outlives a crashed scheduler is reported as an orphan and its task is not re-verified until it ends | Enforced on POSIX; on Windows the child process identity is tracked, grandchildren may escape | `test_crash_mid_execution_resumes_without_false_pass_or_duplicates` |

## Agents (SEC-03, SEC-05)

| Control | Kind |
|---|---|
| A process adapter starts the agent with a reduced environment, git push/credential isolation and its session identity | **Cooperative.** The agent controls its own subprocesses and can unset these variables. It stops accidental pushes; server-side branch protection is what prevents a determined push. Test: `test_an_agent_process_is_started_without_push_or_credentials_and_its_log_is_redacted` |
| Agent output reaches disk only through the redacting writer | Enforced for what the harness writes |
| Handoffs, exports, context packets, task notes, the event log and approval reasons are redacted before storage | Enforced (pattern- and value-based) — `test_d8_secrets_from_a_handoff_are_redacted_everywhere` |
| Handoffs must match the live claim, its session, generation, worktree, phase and real git state; evidence must be a passing, untampered run at the submitted head | Enforced (`test_adversarial_integrity.Handoffs`, `Evidence`) |

## Evidence and acceptance integrity (COR-01, COR-07, SEC-06)

- Each finished run has a digest over its row; the digest is also written into the hash-chained event log.
  Reuse and acceptance recompute it, and check that log files still match their hashes.
- Checks run in a **fresh, harness-owned, detached checkout of the exact commit** (one per verification, under
  `<project>.worktrees/<id>/_verify/`), never in the agent's worktree. Ignored files, `assume-unchanged` /
  `skip-worktree` index flags and untracked data an agent leaves behind are invisible to the checks. Only runs
  made in such a checkout are reused as evidence or accepted.
- A reserved task branch that exists before the harness created its worktree is never adopted (quarantined);
  integration worktrees must be exactly at the head the harness recorded.
- An independent review never replaces deterministic checks: a reviewer can claim only after the checks
  (declared, tier- and impact-widened) passed at the exact head.
- A task is VERIFIED only through an immutable `verifications` row bound to the exact head, every repository
  checkpoint, the trust hash, the command list and the passing run ids. HEADs are snapshotted before and after
  checks; a commit or dirty file appearing during checks discards the result.
- Acceptance (including automatic acceptance on restart) revalidates that row against the live worktrees and
  evidence. Any drift sends the task back to verification.
- Release checkpoints (tier 4 or `release: true`) with `ci.required_hosted_checks` additionally need every
  required hosted check to report `success` **for that exact SHA**. Missing, pending, skipped, cancelled,
  neutral, failed or wrong-SHA results, an unreadable source, and (with `ci.require_branch_rules`) unknown
  branch rules all block. Results must be keyed by the exact commit; a cached answer is not reused when the
  required list or the source changes; every cached verdict, success included, is reused for at most
  `poll_seconds`, and the gate is re-applied at every completion, including after the final owner decision.
- **Pull-request provenance:** for `pull_request` workflows GitHub tests a synthetic merge of the head into the
  base branch at run time, while check runs report the PR **head** SHA. The gate binds to that head SHA
  exactly, so a green result certifies "this head, merged with the base as it was when the run started"; if
  the base has moved since, the result may be stale. The freshness bound limits that window; require
  "branches must be up to date" in branch protection (owner action O-02) to close it. A tier-4 task in a project **without** `ci.required_hosted_checks` is
  accepted on local checks and records a `release_gate_not_configured` event — configure hosted checks for
  real release checkpoints. The harness never pushes, merges or triggers workflows.
- Approvals are void once the trusted configuration changes; `restore` accepts only a backup of the same
  project bound to the same owner key; integration worktrees must be exactly where the harness left them.

## Not protected (residual risk)

- A hostile process with your OS user can edit `state.db`, harness source files, the bound owner public key,
  your git config and anything else you can write. The hash chain and digests detect careless edits, not
  someone who recomputes them.
- Approved tests still execute code agents wrote, with your rights and (unless enforced above) your network.
- Redaction is pattern- and value-based; transformed or split secrets can pass through.
- `.gitattributes` filters configured in your global git config still apply to the harness's git calls.
- On Windows there is no network enforcement and process-tree tracking is best-effort.
- The owner passphrase can be captured by a keylogger running as your user.

## Recommended deployment for untrusted agents

1. Run agents under a **separate OS account** (or VM/container) that cannot read your owner key file,
   `.harness/state.db`, credential stores or SSH keys. Give that account write access only to the worktree
   folder.
2. Turn on **server-side branch protection / rulesets** for `main` (required status checks, no direct
   pushes). This is an owner action; the harness cannot change repository settings.
3. Keep production credentials out of every account that runs agents or tests.
4. Set `security.network_isolation: "required"` on Linux hosts that support it.
