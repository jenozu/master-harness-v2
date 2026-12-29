# Local execution

No AI is involved. `harness checks run [ids…]` runs approved commands against the control checkout;
`checks verify <task>` runs a task's checks against its candidate; `evidence show <run>` shows one record.
(`.\Run-Checks.ps1` runs all mandatory ones.)

- Argument vectors only, `shell=False`, minimal environment, no stdin, process tree killed on timeout or cancel.
- Statuses: PASSED, FAILED, TIMEOUT, CANCELLED, INTERRUPTED, INFRA_ERROR. Aggregate is PASSED only when every
  mandatory check passed; skipped or missing is INCOMPLETE; nothing to run is EMPTY.
- Each attempt is a new immutable record in the database with logs in `.harness/runs/run-NNNNNN/`, hashed.
- Reuse requires: same command definition, same content (commit tree, or `inputs` plus lockfiles; the exact
  commit for tier 4), same platform, Python version and passed variables, clean tree, intact logs.
  `modifies_files` commands are never reused. `--no-reuse` forces execution.
- `inputs` narrows reuse only with a component map that lists the command (see CI_OPTIMIZATION); otherwise the
  whole tree counts. An incorrect map (for example a missing `depends_on`) can still allow a stale pass.
- Of other programs, only the executable and those listed in `toolchain` are part of the key; after upgrading an
  unlisted one, use `--no-reuse`.
