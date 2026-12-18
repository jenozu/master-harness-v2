# Coordinator handoff (machine-readable: `handoff.json`)

**Status:** phases 0-7 built and passing on Windows; phase 8 partial; **not accepted**.

**Git:** pushed. `main` holds only the specification; draft PR #1 (`build/v2` → `main`) is open, **do not merge**.
Repository is public (owner's decision, 2026-12-18; a brief switch to private was reverted at their request).
Hosted CI, one run on `0fcdee0`: ubuntu 55/55, macOS 55/55, Windows 55/55. Code checkpoint `f905698`
(`harness/`, `tests/` unchanged since; later commits add docs, `benchmarks/` and a CI timeout).

**Blockers:** none for the audit. Owner actions: audit sign-off, real-agent trial, acceptance.

## Next
1. Independent audit: `AUDIT_ASSIGNMENT.md`. Pushing further commits re-runs CI; use `[skip ci]` for docs-only commits.
2. Owner-initiated real-agent trial; then owner acceptance decision.

## Do not
Run `harness trust`, approve gates, start real-agent trials, merge, or mark acceptance.

## History scan before publication (at `f905698`)
Pattern search over every blob and commit message (no dedicated scanner installed): no real credentials; hits
were the redaction regex, a dummy test token and loopback addresses. Sensitive but not secret: the spec and
audit mention the owner's trading applications, and every commit carries the owner's email address.

## Resume
Read this, `ROADMAP.md`, `ACCEPTANCE_TESTS.md`, `LIMITATIONS.md`. Do not rebuild completed phases.
