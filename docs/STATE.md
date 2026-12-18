# Coordinator handoff (machine-readable: `handoff.json`)

**Status:** phases 0-7 built and passing on Windows; phase 8 partial; **not accepted**.

**Git:** work on `build/v2`; `main` holds only the specification. Nothing pushed. Code checkpoint `f905698`
(`harness/`, `tests/` unchanged since; later commits add docs, `benchmarks/` and a CI timeout).

**Blocker:** `jenozu/master-harness-v2` is PUBLIC (checked, anonymous HTTP 200). The owner approved publishing
on condition it is private. Owner makes it private, or explicitly approves public publication.

## Then, in this order
1. Re-check visibility. `git push origin main build/v2`; open a **draft** PR `build/v2` → `main`. Do not merge.
2. That PR triggers one matrix run. Make no further pushes while it runs; record results with `[skip ci]`.
3. Independent audit: `AUDIT_ASSIGNMENT.md`.

## Do not
Run `harness trust`, approve gates, start real-agent trials, merge, or mark acceptance.

## History scan before publication (at `f905698`)
Pattern search over every blob and commit message (no dedicated scanner installed): no real credentials; hits
were the redaction regex, a dummy test token and loopback addresses. Sensitive but not secret: the spec and
audit mention the owner's trading applications, and every commit carries the owner's email address.

## Resume
Read this, `ROADMAP.md`, `ACCEPTANCE_TESTS.md`, `LIMITATIONS.md`. Do not rebuild completed phases.
