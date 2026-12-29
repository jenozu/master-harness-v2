# Instructions for agents working on this repository

- Read `docs/STATE.md` first, then `ROADMAP.md`. The spec is `master-harness-v2.md`.
- Run `python -m unittest discover -s tests` before committing; run one module while iterating.
- Standard library only, with one authorized exception: `cryptography` (owner signing, D.01). Use `python -m pip`, never `pip.exe` (Windows Smart App Control).
- Never add `shell=True`, inline-code execution, force pushes, resets or worktree deletion.
- A behaviour claimed in docs needs a test.
