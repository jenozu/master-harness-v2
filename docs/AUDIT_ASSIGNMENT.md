# Assignment: independent audit of master-harness-v2

Paste everything below into a fresh agent session, preferably a different provider from the author (Claude).

---

You are auditing software you did not write. Repository: this working copy (or
https://github.com/jenozu/master-harness-v2 once published), branch `build/v2`. Specification:
`master-harness-v2.md`, which is authoritative. Record the exact commit you audit.

**Rules.** Read-only with respect to the source: change no code, do not push, merge, run `harness trust` in
this repository, approve anything, or start other agent CLIs. Work in a disposable clone; build attack
fixtures in temporary directories. Treat the author's documents as claims to test, not evidence.

**Audit, in this order**
1. **Security.** Try to: run an unapproved command; widen permissions from a task worktree (manifest, hooks,
   git config, filters, symlinks/junctions, `pinned_files`); get out-of-scope changes accepted (renames,
   submodules, case tricks, mode changes); forge evidence or reuse a stale pass (undeclared inputs, tool
   upgrades); leak secrets into logs or the database; approve as an agent; reach the dashboard cross-origin.
2. **Concurrency and recovery.** Races between claim, verify, accept, reconcile and two CLI processes; crashes
   between transactions; stuck states; stale workers; lock leaks; unbounded retry loops; POSIX zombie and
   process-group handling.
3. **Correctness.** `core.py`, `scheduler.py`, `executor.py`, `graph.py`, `ci.py`, `gitops.py`. Include paths
   with no test (see `docs/ACCEPTANCE_TESTS.md`, "Implemented but untested").
4. **Architecture.** Layer separation (spec §4), provider independence (§19), maintainability, schema
   migration story.
5. **Specification compliance.** Every requirement in §1-§38, not only §32: met / partial / missing / cannot
   verify, with file:line. Check the author's gap list is complete and the V1 comparison
   (`docs/COMPARISON.md`) is fair.

**Evidence standard.** A finding needs a reproduction (commands or a test) or an exact code path. Say what you
could not check. Run the suite once; do not rerun it without reason.

**Report** as `AUDIT_REPORT.md` outside the repository: commit SHA, environment, findings ranked
critical/high/medium/low (file:line, scenario, suggested fix), the compliance table, and a recommendation:
accept / accept with conditions / reject. The recommendation is not acceptance; the owner decides.
