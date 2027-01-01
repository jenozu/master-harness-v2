# Instructions for agents working on this repository

- Read `docs/STATE.md` first, then `ROADMAP.md`. The spec is `master-harness-v2.md`.
- Verify before committing as described under **Verification** below.
- Standard library only, with one authorized exception: `cryptography` (owner signing, D.01). Use `python -m pip`, never `pip.exe` (Windows Smart App Control).
- Never add `shell=True`, inline-code execution, force pushes, resets or worktree deletion.
- A behaviour claimed in docs needs a test.

## Verification
**Routine changes: focused and dependency-aware.** Run the tests that cover what you changed and what depends
on it, for example `python -m unittest discover -s tests -p test_execution.py`. The full suite is not required
before every commit. Documentation-only changes need no tests unless they change a claimed behaviour or a file
that a test reads.

**Escalate to the full suite** (`python -m unittest discover -s tests`) when:
- you cannot tell what the change affects, or a changed file maps to no test;
- the change touches shared behaviour (`core`, `db`, `config`, `state`, `executor`, `incremental`, `authz`,
  `gitops`, `util`), shared test support, dependencies or packaging;
- the change touches security, evidence, acceptance or release-gate code, or `.github/**`;
- a focused check fails in a way the change does not explain.

The hosted full matrix on the pushed commit can satisfy an escalation. Report it as pending until it has
completed successfully.

**Release: comprehensive and mandatory.** A release needs every mandatory check at the exact final SHA and a
green hosted `required` check (Linux Python 3.10 and 3.12, Windows Python 3.12). Focused or reused local
results never replace it.

**Evidence integrity.** Record the exact SHA with every result. Never report a skipped, reused or historical
check as newly executed, and never carry evidence across an incompatible evidence-key policy. Never weaken or
skip a security gate or test to get a pass.
