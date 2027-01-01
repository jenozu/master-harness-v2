# Coordinator handoff (machine-readable: `docs/remediation/handoff.json`)

**Status:** release preparation INT.01-INT.04 complete on `build/v2`; stopped at the Windows desktop acceptance
gate. **Not accepted** — only the owner grants acceptance.

**Git:** draft PR #1 (`build/v2` → `main`), **do not merge**. Audit branches are preserved and unmodified. No force
pushes.

**Read first:** `docs/remediation/release-preparation/REPORT.md` and `HANDOFF.json`; verification rules in
`AGENTS.md`; earlier history in `docs/remediation/`.

**Scope:** V2.0 is restricted (D.02) and supports Windows and Linux (D.03). macOS and hardened isolation are V2.1.

**IM.08 (Windows acceptance correction):** older passing evidence could be reused after a newer failure, and a
completed task's plan described its candidate worktree without saying so. Fixed on `build/v2`; see
`docs/remediation/release-preparation/IM08_HANDOFF.md`. The owner's Windows retest is pending.

## Next
1. Confirm hosted `required` is green at the PR head SHA.
2. Owner: enable branch protection on `main` with the `required` check (it was not protected when checked).
3. Owner: Windows acceptance and real-provider trial (`release-preparation/WINDOWS_ACCEPTANCE.md`).
4. Owner: acceptance, then merge.

## Do not
Run `harness trust` or approvals with the owner's key on the owner's behalf, start real-agent trials, merge,
change repository settings, or mark acceptance.
