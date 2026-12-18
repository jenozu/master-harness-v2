# CI optimisation (planning only)

`harness ci plan --base origin/main [--head HEAD] [--tier 1-4]` lists selected checks with reasons, what is
deferred, evidence that still applies, and hosted checks that remain required. It never edits a workflow.

Tiers: 1 changed components · 2 (default) plus dependents · 3 plus `integration_checks` · 4 every mandatory
check at the exact commit. Docs-only changes get `ci.docs_checks`. Lockfiles, manifests, workflows,
migrations, auth/security files, unmapped paths, no diff or no components → everything.

Task verification uses the same planner to **add** checks to a task's declared ones, never remove.

A local pass does not replace a hosted check unless you list it in `ci.local_equivalent`. The harness does not
read GitHub check results; verify those yourself. "projected_checks_avoided" is a projection, not a saving.
