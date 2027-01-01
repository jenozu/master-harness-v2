# Windows setup

These steps use **Command Prompt** (press Start, type `cmd`, press Enter), not PowerShell. That way no
PowerShell security setting has to change. Run one line at a time and stop if a line shows an error.

## 1. Install two programs (once)
- **Python** from <https://www.python.org/downloads/windows/>. 3.10 or newer is supported; **3.12 is
  recommended** because it is the version tested on Windows in CI (3.12.10 is the last 3.12 release with a
  Windows installer). In the installer, tick **Add python.exe to PATH**.
- **Git for Windows** from <https://git-scm.com/download/win>. The default choices are fine.

Close Command Prompt, open it again, and check both:
```bat
python --version
git --version
```
Each must print a version number. If `python` opens the Microsoft Store or prints nothing, Python is not on
PATH: run the installer again and tick that box.

## 2. Download the harness
```bat
mkdir C:\harness
cd /d C:\harness
git clone --branch build/v2 https://github.com/jenozu/master-harness-v2.git
cd master-harness-v2
```
Until `build/v2` is merged, the `--branch build/v2` part is needed.

## 3. Install it (required)
```bat
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -e .
python -c "import cryptography; print(cryptography.__version__)"
harness.bat --help
```
- The second line turns on a private Python environment for the harness. Your prompt then starts with `(.venv)`.
- The third line needs an internet connection. It installs the harness and the `cryptography` package, which
  is **mandatory**: without it you cannot create your signing key or approve anything.
- The fourth line must print a version number.
- Use `python -m pip`, never `pip.exe`: Smart App Control can block the latter. If Windows blocks any step,
  stop and write down the message. Do not turn off a security feature to get past it.

**Every time you open a new Command Prompt**, run these two lines first:
```bat
cd /d C:\harness\master-harness-v2
.venv\Scripts\activate.bat
```

## 4. Create your signing key (once per computer)
```bat
harness.bat owner show
```
- If it prints a fingerprint in the new format, you already have a key. Do not create another.
- If it says there is no owner key, run `harness.bat owner init` and choose a long passphrase. Typed characters
  do not show on screen. The passphrase is never stored and cannot be recovered. Never put it in a chat, a file
  or an agent window. Back up `%APPDATA%\master-harness\owner.key`.
- If you have a key from an older version of the harness, follow [OWNER_KEY_MIGRATION](OWNER_KEY_MIGRATION.md)
  instead.

`harness.bat doctor -C C:\path\to\project` checks the setup. Before a project has been set up it reports
`PROBLEM project configuration`, which is expected.

## 5. Use it on a project
Replace `C:\work\myapp` with your project folder (a Git repository with at least one commit).
```bat
harness.bat init -C C:\work\myapp
harness.bat discover --write -C C:\work\myapp
```
`discover` proposes commands in `.harness\commands.proposed.json` and runs nothing. Copy the commands you
approve into `.harness\commands.json`, and write `.harness\plan.json` (see [TASK_SCHEMA](TASK_SCHEMA.md)). Then:
```bat
harness.bat validate -C C:\work\myapp
harness.bat trust -C C:\work\myapp
harness.bat start -C C:\work\myapp
harness.bat status -C C:\work\myapp
```
`trust` shows what will be allowed to run and asks for your passphrase. Read it before you agree. After a
restart or crash, use `harness.bat resume -C C:\work\myapp`.

## Optional: double-click and PowerShell launchers
`start-harness.bat`, double-clicked, uses your main Python, not `.venv`. To use it, open a **new** Command
Prompt (without activating) and run `python -m pip install "cryptography>=42"` once.

`Start-Harness.ps1`, `Resume-Harness.ps1`, `Run-Checks.ps1`, `Show-Status.ps1` (each takes `-Project`) and
`harness.ps1` work if your PowerShell policy already allows scripts. If it does not, use the commands above.

## Windows limits in V2.0
`network: false` is recorded but not enforced, and grandchild processes of a check can outlive a crash (see
[SECURITY_MODEL](SECURITY_MODEL.md) and [RELEASE_V2_0_RESTRICTIONS](RELEASE_V2_0_RESTRICTIONS.md)). Use the
harness only on low-risk projects without production credentials. `"{python}"` in a command means the
interpreter running the harness, which avoids the Store alias. Keep project paths short: worktrees live in
`<project>.worktrees\<project-id>\<task>` and Windows path limits apply.
