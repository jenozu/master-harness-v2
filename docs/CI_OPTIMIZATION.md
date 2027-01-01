# CI optimisation and the hosted release gate

## Planning (development feedback)
`harness ci plan --base origin/main [--head HEAD] [--tier 1-4]` lists selected checks with reasons,
`omitted_reasons` for every check it leaves out, evidence that still applies, and hosted checks that remain
required. It never edits a workflow.

Tiers: 1 changed components · 2 (default) plus dependents · 3 plus `integration_checks` · 4 every mandatory
check at the exact commit. Docs-only changes get `ci.docs_checks`. Lockfiles, manifests, workflows,
migrations, auth/security files, unmapped paths, no diff or no components → everything.

## Incremental verification (what is re-run, and why)
Every verification first decides, per required check, **reuse** or **run**, from deterministic inputs only:
the evidence key's recorded components (command definition, relevant content — declared `inputs` plus
dependency lockfiles, or the whole tree — platform, Python version, passed-through environment), the git diff
between the earlier evidence's commit and the candidate, the checkout the evidence ran in (only clean harness
verification checkouts count) and its integrity (row digest, log hashes). A check is reused only when its key
is identical; otherwise it runs and the reason is recorded, e.g. `relevant content changed: web/b.js`,
`command definition changed`, `Python version differs`, `earlier evidence is corrupted`.

- **A newer failure withdraws an older pass.** A later clean run that FAILED or timed out on the same inputs, in
  any checkout and either evidence scope, stops reuse of the earlier pass and blocks acceptance that relies on
  it, until a newer verification pass exists. Infrastructure errors, cancellations, interruptions and runs on
  uncommitted changes are not verdicts on the committed inputs and do not count. No record is altered.
- `harness checks plan <task>` shows the decisions before running anything, and names the commit it evaluated.
  An unfinished task is planned against its candidate worktree. A completed task is planned against the
  repository's current checkout, with its accepted commit and runs listed as history. `checks run` tests the
  current checkout.
- **Accepted is not the same as verified now.** `status` and the dashboard list completed tasks whose mandatory
  checks have no applicable pass for the current checkout. `checks run` never creates reusable evidence and
  `checks verify` refuses a completed task: the note clears when the checkout again matches verified inputs, or
  when a new task verifies the newer commit.
- Each verification records a `verification_metrics` event: checks available, selected, executed, reused,
  skipped/refused, evidence invalidated with reasons, seconds; `harness metrics` totals them. Reused results
  are always marked reused, never reported as newly executed.
- An interrupted verification resumes by reusing the checks that completed.
- `harness reassess --since <sha>` writes a targeted reassessment packet: changed files, affected tasks and
  why, downstream tasks, unaffected tasks with their last verification, and the impact plan with omitted-check
  reasons — so a reviewer (human or agent) examines the change, not the whole project. Both the plan and the
  packet call earlier evidence "applies (validated …)" only when it passes the same validation execution uses;
  otherwise they say "unvalidated candidate" (QA02-F5).
- Escalation: broad files (lockfiles, workflows, migrations, security paths), unmapped paths and missing
  components select every mandatory check; tier 4 and `--release` always do.
- **Evidence key policy v3** (QA02-F1/F2/F3): a scoped command's key covers its `inputs`, the paths of every
  component that runs it and their transitive `depends_on` closure, every unmapped non-documentation file,
  shared build/test configuration (`tsconfig.json`, `*.toml`, `*.cfg`, `conftest.py`, …), lockfiles and file
  modes; plus the effective environment (inherited variables such as `LANG`, `PATH`, `TEMP`, `TMP` and
  `TMPDIR`, command env, passthrough values, isolation policy) and the identity of the executable and of
  programs listed in the command's `toolchain`. A toolchain program that cannot be identified makes the
  evidence non-reusable. Keys from older policies are never reused.
- **Missing or incomplete component maps** count the whole tree: no component describes the repository, no
  component lists the command, or a component in its closure declares no `paths`. With several repositories,
  a component must name its `repository` to scope anything. So reuse across commits needs a component map;
  without one, evidence is reused only while the whole tree is unchanged. A `depends_on` edge left out of an
  otherwise complete map cannot be detected.
- Measured example (`python benchmarks/incremental.py`, six mapped components, 0.4 s per check, policy v3):
  six verifications selected 36 checks, executed 11 and reused 25; 5.83 s of verification calls against 14.4 s
  of check time if all had run. The same script without its component map executed all 36 (17.6 s). Seconds
  exclude verification-checkout creation and wider orchestration; they are not end-to-end resource consumption
  (synthetic project; no token or cost figures).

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
pull request diff, skips the Windows/Linux matrix only for documentation-only pull requests, and always
reports one stable check named `required` that fails if any test job failed, was cancelled or did not run when
it should have. The matrix is Linux (Python 3.10 and 3.12) and Windows (Python 3.12); macOS is deferred to V2.1
(owner decision D.03). Make `required` the required status check in branch protection (owner action).
