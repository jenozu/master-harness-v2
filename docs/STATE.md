# Project state and handoff

Branch `build/v2` (local). `main` holds only the specification. Nothing has been pushed.
Built by one agent (Claude Code) in one session; no sub-agents, so no independent review of this code yet.

## Done
Phases 0-7 and the Windows part of phase 8. Checklist: `ROADMAP.md`. Evidence: 55+ tests
(`python -m unittest discover -s tests`), demo (`python examples/demo/run_demo.py`), pilot on a disposable
clone of master-harness (baseline passed; 121 tests, 15 skipped; 124 s, then reused in 0.1 s).

## Open, in order
1. Owner: authorise pushing to `jenozu/master-harness-v2`.
2. Run the CI matrix (opening a pull request does) to verify Linux and macOS.
3. Independent review of `harness/core.py`, `executor.py`, `scheduler.py` by a different agent.
4. Owner: try one small task with a real agent CLI (`docs/PROVIDER_ADAPTERS.md`).
5. Optional self-hosting: `harness trust` then `harness start` in this repository.

## Defects found and fixed during the build (keep their tests)
Notes cleared on state change; unanswered HUMAN task satisfied dependencies; stopped agent sessions re-dispatched
without using a retry; non-interactive `trust` crashed on Windows; tier-4 task skipped mandatory checks; `.txt`
and `docs/**` classed as documentation.

## Resume
Read this file, `ROADMAP.md`, `docs/LIMITATIONS.md`. Do not rebuild completed phases.
