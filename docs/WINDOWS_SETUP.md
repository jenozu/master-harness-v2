# Windows setup

Install a supported Python 3.10+ distribution and ensure the interpreter is available to the current user. Create a virtual environment with `python -m venv .venv`, activate it with `.\.venv\Scripts\Activate.ps1`, and install the project with `python -m pip install -e .`. The setup deliberately uses `python -m pip` rather than assuming `pip.exe`.

Run `Start-Harness.ps1` for initialization and discovery, `Show-Status.ps1` for status, `Run-Checks.ps1` for deterministic tests, and `Resume-Harness.ps1` after a restart or interruption. The launchers do not require administrative permissions or weakened Windows security settings.

If local execution is blocked by endpoint policy, preserve the evidence of that infrastructure failure, use an approved alternate interpreter or execution environment, and do not claim tests passed. Do not bypass Windows security controls merely to run the harness.
