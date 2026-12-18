# Reference audit

## Scope

The requested reference is `https://github.com/jenozu/master-harness`. The audit was attempted before implementation as required. The available public fetch endpoints did not return the repository metadata, tree, README, or branch head, and direct `git ls-remote` was unavailable because the local execution environment could not resolve GitHub. Therefore no reference SHA or source behavior is invented.

## Verified target baseline

The target repository `jenozu/master-harness-v2` is public, uses `main`, and was observed through its public API with one commit: `6a5843f8468f2eedb1799ec7b48416602051171a`, `docs: add project specification`. Its visible root contained only `master-harness-v2.md`. The local workspace initially contained that specification and no `.git` directory.

## V2 design decisions

V2 preserves the useful requested concepts—task graphs, deterministic checks, evidence, handoffs, recovery, provider independence, and human gates—but redesigns them around transactional SQLite state, explicit command authorization, isolated worktrees, lease fencing, and exact evidence fingerprints. The current source and tests document the verified foundation. A complete comparison against the original implementation is blocked until the reference is accessible through an authorized GitHub integration or local clone.

## Required follow-up

Retry the audit through the configured GitHub connector or a supplied read-only clone. Record the exact reference SHA, inspected paths, retained behaviors, limitations, and comparison updates before marking AC-01 complete.
