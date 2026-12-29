# Decision register (remediation)

Reversible engineering decisions made during remediation, with reasoning. Consequential decisions that belong
to the owner are listed separately at the end.

| ID | Decision | Reasoning | Reversible? |
|---|---|---|---|
| D-01 | Owner identity = passphrase-sealed signing key, not an OS account or external service | Stdlib-only rule; works offline on Windows/Linux/macOS; an agent without the passphrase cannot sign. Env/TTY guards kept only as convenience | Yes (key format versioned `master-harness-owner-key/1`) |
| D-02 | RSA-FDH (SHA-256 full-domain hash) implemented with the standard library | No asymmetric primitive in the stdlib and no third-party dependencies allowed. Verification needs no secret, so automatic acceptance stays possible. Not cryptographer-reviewed (stated in SECURITY_MODEL) | Yes; replaceable behind `authz.Signer`/`verify` |
| D-03 | Trust-on-first-use binding of the owner key per project; rotation signed by the outgoing key | Avoids a central registry; rotation is explicit and evented | Yes |
| D-04 | Approvals bind to exact checkpoint; recorded approvals no longer match `''` | Spec §24 "applicable checkpoint"; the wildcard was a bypass (NEW-03) | Yes |
| D-05 | Script files run by a command are pinned by default (`pin_scripts: true`) | SEC-07; opt-out is explicit and visible at trust | Yes |
| D-06 | `network: false` enforced via Linux user+net namespaces when available; `best-effort` default, `required` opt-in | Only stdlib-reachable OS mechanism; many hosted Linux runners restrict unprivileged namespaces, so `required` by default would break ordinary use | Yes (policy key) |
| D-07 | Git push/credential isolation through `GIT_CONFIG_COUNT` env (credential.helper='', pushInsteadOf → unusable scheme, ssh/askpass disabled) | Works for every git ≥ 2.31 without touching user or repo config; enforced for commands, cooperative for agents | Yes |
| D-08 | Leftover process groups of finished commands are killed | Prevents orphaned side effects after a pass; a check that intentionally daemonizes must not be a verification command | Yes |
| D-09 | Release gate applies to tier-4 or `release: true` tasks only when `ci.required_hosted_checks` is configured | Ordinary development tasks stay local and fast (spec §20/§23); release checkpoints fail closed | Yes |
| D-10 | Hosted CI read via unauthenticated/optional-token REST GETs, cached per `poll_seconds` | No paid service; no continuous polling; a 401 with an invalid token retries anonymously (public repositories) | Yes |
| D-11 | Candidate B dataclasses not adopted; typed handoff field map instead | See CANDIDATE_B_DECISIONS | Yes |
| D-12 | Implementation by one agent serially; verification by a separate fresh agent | Nearly every finding touched `core.py`; exclusive file ownership would have serialized the work anyway, and parallel edits to one file risk conflicts. Verification separation is what the assignment requires most | n/a |
| D-13 | `verify()` result discarded on mid-check HEAD movement and the task BLOCKED (not retried automatically) | Which commit is the candidate is then ambiguous; a person decides | Yes |
| D-14 | Continuation handoffs (`status: "continue"`) require new commits and recovery instructions, bounded by `max_continuations` | Spec §18 continuation; prevents planning-only "progress" (AC-24) | Yes |
| D-15 | Repository CI: no `paths-ignore`; `changes` job + stable `required` aggregate | Docs-only PRs still get a required check; matrix skipped only when the cumulative PR diff is docs-only | Yes |

## Owner decisions (not taken by the implementer)
| ID | Decision needed | Default until decided |
|---|---|---|
| O-01 | Run agents under a separate OS account / VM? | Same account; residual risk documented |
| O-02 | Branch protection on `main`: make `required` the required status check; block direct pushes | Not configured by the harness (no permission and not authorized) |
| O-03 | Which hosted checks are required for releases of *other* projects | Per project `ci.required_hosted_checks` |
| O-04 | Real-provider trial (Claude Code, Codex) on a disposable repository | Not run; presets documented only |
| O-05 | Final acceptance | Not granted |
