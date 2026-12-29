# Windows setup

1. Install Python 3.10+ (python.org) and Git for Windows.
2. Clone this repository anywhere.
3. `python -m pip install -e .` for a `harness` command (use `python -m pip`, not `pip.exe`: Smart App
   Control can block the latter). Skip this and use `harness.bat` or `harness.ps1` instead.
4. `.\harness.bat owner init` once (choose a passphrase; it is never stored).
5. `.\harness.bat doctor -C C:\path\to\project`

## Quick start
```powershell
.\harness.ps1 owner init                              # once per machine
.\harness.ps1 init -C C:\work\myapp
.\harness.ps1 discover --write -C C:\work\myapp      # proposes commands; runs nothing
# copy approved commands into .harness\commands.json, write .harness\plan.json
.\harness.ps1 validate -C C:\work\myapp
.\harness.ps1 trust -C C:\work\myapp                 # passphrase: you sign what may run
.\Start-Harness.ps1 -Project C:\work\myapp           # runs until done or something needs you
.\Resume-Harness.ps1 -Project C:\work\myapp          # after a restart, crash or shutdown
```

On Windows `network: false` is recorded but not enforced, and grandchild processes of a check can outlive a
crash (see SECURITY_MODEL). The owner key file is protected by your user profile's ACLs and its encryption.

Launchers: `Start-Harness.ps1`, `Resume-Harness.ps1`, `Run-Checks.ps1`, `Show-Status.ps1` (each takes
`-Project`), `harness.ps1`, `harness.bat`, `start-harness.bat` (double-click).

If your PowerShell execution policy blocks `.ps1` files, use the `.bat` files. No security setting needs to
change. `"{python}"` in a command means the interpreter running the harness, which avoids the Store alias.
Paths with spaces work because commands are argument lists. Keep project paths short: worktrees live in
`<project>.worktrees\<project-id>\<task>` and Windows path limits apply.
