# Security model

## Protected against
- Running unapproved commands: manifest only, hash-trusted, no shell, no inline code.
- An agent widening its own permissions from a worktree: policy is read from the control checkout.
- Out-of-scope changes being accepted, including renames. Path traversal and link/junction escapes.
- Claiming success without evidence; rewriting history or run records (triggers plus an event hash chain).
- Git hooks or fsmonitor running under the harness's own git calls.
- Secrets in logs: passed-through values and common token shapes are redacted before writing.
- Dashboard exposure: loopback bind, host check, read-only, escaped, restrictive CSP.

## Not protected against (residual risk)
- **A manifest is authorisation, not a sandbox.** Approved tests execute code agents wrote, with your user
  rights, network and home directory (`HOME`, `APPDATA` are passed so tools work).
- A hostile local process can edit `state.db`, unset `HARNESS_AGENT_ID` or fake a terminal. The hash chain
  detects careless edits, not someone who recomputes it.
- `.gitattributes` filters configured in your git config still apply.
- Redaction is pattern-based and line-by-line; transformed or multi-line secrets can pass through.
- `network: false` is declared, not enforced.
- Cached/pinned script checks cover only the files you list in `pinned_files`.

For untrusted code use a VM, container or separate account, and keep credentials out of that account.
