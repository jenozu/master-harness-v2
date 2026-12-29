# REL.01 — V2.0 release preparation

**Status: stopped at the Windows desktop acceptance gate. Not accepted, not merged.**

| | |
|---|---|
| Implementation checkpoint | `caf4c3588a6b49e54af25949c875b63c2bc14b4a` |
| Final SHA | the head of `build/v2`, shown at the top of the PR #1 description (a commit cannot contain its own SHA) |
| Hosted CI | <https://github.com/jenozu/master-harness-v2/pull/1/checks> (run URL for the final SHA in the PR description) |
| Windows acceptance | [WINDOWS_ACCEPTANCE.md](WINDOWS_ACCEPTANCE.md) |
| Evidence | [EVIDENCE.md](EVIDENCE.md) · [HANDOFF.json](HANDOFF.json) |

The commit after the implementation checkpoint adds this folder and one Python-version recommendation in
`docs/WINDOWS_SETUP.md`; workflow, code and tests are identical.

## Corrections
- **INT.01 (D.03).** macOS job removed; matrix is Linux 3.10/3.12 and Windows 3.12. `required` still fails on a
  failed, cancelled or skipped mandatory job, and now also when change classification gives no answer. New
  `tests/test_release_gate.py`. Release restrictions, roadmap, spec traceability, decisions, acceptance matrix,
  limitations and CI docs updated. The specification file itself is unchanged.
- **INT.02.** `AGENTS.md`: focused verification by default, listed escalation triggers, mandatory release
  verification, evidence integrity rules.
- **INT.03.** README, Windows setup and getting started: `cryptography` install is mandatory. Windows steps
  rewritten for Command Prompt. Also fixed: `./harness.sh` is not committed as executable, so docs say
  `sh harness.sh`; `start-harness.bat` uses the system Python, not `.venv`.
- **INT.04.** See EVIDENCE.md.

## Open items
1. Hosted `required` at the final SHA: confirm it is green.
2. `main` is **not branch-protected** (read on 2026-12-29; no rulesets either). Enabling it is the owner's action.
   Settings were not changed.
3. Windows desktop trial, real Claude Code and Codex trial, owner key status: not executed.
4. Not verified: whether Smart App Control allows the compiled parts of `cryptography`.
5. `doctor` does not check that `cryptography` is importable, and `harness/__init__.py` still says "standard
   library only". Both left unchanged to keep application code at the reviewed state.
6. Nonblocking: QA02-N1, QA03-R2-N01. V2.1: macOS, hardened isolation, non-blocking external waits.
7. `pull_request` runs check out GitHub's merge of the head into `main`, not the head itself. `main` (`1bfad70`)
   has two commits that `build/v2` lacks, a change and its revert, with no net file difference. A local trial
   merge gave a tree identical to `build/v2`, so the tested files equal the head's while `main` is unchanged.
