# Getting started

1. Create a virtual environment and install with `python -m pip install -e .`.
2. Run `harness init` or `Start-Harness.ps1`.
3. Run `harness discover` to create `.harness/inventory.json`.
4. Add tasks through `harness task add`; use `--depends-on` for typed completion dependencies.
5. Inspect eligibility with `harness next` and state with `harness status`.
6. Run `Resume-Harness.ps1` after interruption.
7. Export a portable summary with `harness export path.json`.

The current CLI is intentionally deterministic and provider-neutral. Agent sessions use a mock/manual protocol until an authorized documented adapter is configured.
