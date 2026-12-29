# CI optimisation and the hosted release gate

## Planning (development feedback)
`harness ci plan --base origin/main [--head HEAD] [--tier 1-4]` lists selected checks with reasons,
`omitted_reasons` for every check it leaves out, evidence that still applies, and hosted checks that remain
required. It never edits a workflow.

Tiers: 1 changed components · 2 (default) plus dependents · 3 plus `integration_checks` · 4 every mandatory
check at the exact commit. Docs-only changes get `ci.docs_checks`. Lockfiles, manifests, workflows,
migrations, auth/security files, unmapped paths, no diff or no components → everything.

## Release plan (COR-10)
`harness ci plan --release` ignores the caller's base: the diff is taken from the merge-base with the
configured baseline, tier 4 applies, and only this plan reports `certifies_release: true`. A narrow plan for
the last commit can never certify a whole branch.

## Hosted release gate (SEC-06)
A task with `tier: 4` or `release: true`, in a project with `ci.required_hosted_checks`, is accepted only
when every required check reports `success` for its **exact head SHA**:
```json
"ci": {"required_hosted_checks": ["required"],
       "hosted_source": {"type": "github", "repository": "owner/name", "branch": "main"},
       "require_branch_rules": true, "poll_seconds": 600}
```
Missing, pending, skipped, cancelled, neutral or failed results, results for another SHA, an unreadable
source and (with `require_branch_rules`) unreadable branch rules all keep the task VERIFIED and unaccepted.
Checks required by branch rules are added to the list. The GitHub source only reads (check runs, statuses,
rules); a token from `GITHUB_TOKEN`/`GH_TOKEN` is used if present. Results are recorded immutably
(`release_checks`) and re-read at most every `poll_seconds` (no continuous polling).
`harness release check --task <task>` (or `--sha`) reads now.

The harness never pushes: the owner pushes the candidate branch so hosted CI can run on it.

A local pass never replaces a hosted check at release; `ci.local_equivalent` only affects planning output.
"projected_checks_avoided" is a projection, not a measured saving.

## This repository's own workflow
`.github/workflows/test.yml` pins actions to commit SHAs, uses a read-only token, classifies the **whole**
pull request diff, skips the three-platform matrix only for documentation-only pull requests, and always
reports one stable check named `required` that fails if any test job failed, was cancelled or did not run when
it should have. Make `required` the required status check in branch protection (owner action).
