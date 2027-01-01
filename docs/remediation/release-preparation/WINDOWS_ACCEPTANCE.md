# Windows acceptance (owner-run; NOT yet executed)

**Commit to test:** the "Final SHA" at the top of the [PR #1](https://github.com/jenozu/master-harness-v2/pull/1)
description. Below it is written `FINAL_SHA`. Test only after the PR's `required` check is green for that SHA.

**Safety:** use only the throwaway project below. No production credentials, customer data or deployment rights.
No paid API. Do not merge. Never type your passphrase into a chat, a file or an agent window.

**Before you start:** `main` was **not** branch-protected when checked on 2026-12-29. The trial below is local and
pushes nothing. Before any trial that pushes to GitHub, and before merging, open the repository's
**Settings > Branches**, add a rule for `main` and require the status check `required`.

## A. Install
Follow steps 1-3 of [WINDOWS_SETUP](../../WINDOWS_SETUP.md), then in the same Command Prompt:
```bat
git checkout FINAL_SHA
git rev-parse HEAD
python --version
git --version
python -c "import cryptography; print(cryptography.__version__)"
harness.bat doctor
```
`git rev-parse HEAD` must print `FINAL_SHA`. `doctor` may report a missing owner key or project; that is expected.

## B. Test suite on your machine
```bat
python -m unittest discover -s tests
```
It must end with `OK` (some tests are skipped on Windows). This includes evidence-policy, resource contention
and cancellation tests. To see just the contention and cancellation ones:
```bat
python -m unittest discover -s tests -p test_final_corrections.py -k IM03 -k IM04 -v
```

## C. Signing key
Follow step 4 of WINDOWS_SETUP.

## D. Throwaway project
```bat
mkdir C:\harness\trial
cd /d C:\harness\trial
git init
notepad hello.txt
notepad check.py
notepad greet.py
notepad check_greet.py
```
Say **Yes** when Notepad asks to create each file, paste, save and close. Each block is one file.

`hello.txt`
```
hello
```
`check.py`
```python
from pathlib import Path
raise SystemExit(0 if Path("hello.txt").read_text().strip() == "hello" else 1)
```
`greet.py`
```python
def greet(name):
    return ""
```
`check_greet.py`
```python
import runpy
greet = runpy.run_path("greet.py")["greet"]
raise SystemExit(0 if greet("Ada") == "Hello, Ada!" and greet("Lin") == "Hello, Lin!" else 1)
```
Then:
```bat
git add .
git -c user.name=Owner -c user.email=owner@example.invalid commit -m start
cd /d C:\harness\master-harness-v2
harness.bat init -C C:\harness\trial
harness.bat discover --write -C C:\harness\trial
notepad C:\harness\trial\.harness\commands.json
notepad C:\harness\trial\.harness\plan.json
```
Replace the whole content of each file.

`commands.json`
```json
{"commands": {"check-hello": {"argv": ["{python}", "check.py"], "purpose": "hello.txt says hello"}}}
```
`plan.json`
```json
{"phases": [{"id": "1", "name": "Trial"}],
 "tasks": [{"id": "CHECK", "phase": "1", "type": "SCRIPT", "title": "Check hello.txt", "verify": ["check-hello"]}]}
```

## E. Deterministic run, restart, reuse
```bat
harness.bat validate -C C:\harness\trial
harness.bat trust -C C:\harness\trial
harness.bat start -C C:\harness\trial
harness.bat status -C C:\harness\trial
```
Read what `trust` lists before you sign. **Pass:** `start` says `complete: 1/1 accepted`.

Close Command Prompt, open a new one, run the two "every time" lines from WINDOWS_SETUP, then:
```bat
harness.bat resume -C C:\harness\trial
harness.bat checks plan CHECK -C C:\harness\trial
harness.bat metrics -C C:\harness\trial
```
**Pass:** `resume` reports the same 1/1 without redoing work; `checks plan` says `"decision": "reuse"`.

## F. Real agents: Claude Code hands over to Codex
This uses your subscriptions, so decide first that you agree. Record `claude --version` and `codex --version`.
This manual route needs no headless flags and no API key. If either tool asks for a permission you don't want to
grant, decline and record it.

Replace the two files:

`commands.json`
```json
{"commands": {"check-hello": {"argv": ["{python}", "check.py"], "purpose": "hello.txt says hello"},
              "check-greet": {"argv": ["{python}", "check_greet.py"], "purpose": "greet returns a greeting"}}}
```
`plan.json`
```json
{"phases": [{"id": "1", "name": "Trial"}],
 "tasks": [{"id": "CHECK", "phase": "1", "type": "SCRIPT", "title": "Check hello.txt", "verify": ["check-hello"]},
           {"id": "GREET", "phase": "1", "type": "AGENT", "title": "Implement greet",
            "objective": "Step 1: create NOTES.txt with a one-line plan. Step 2: make greet(name) in greet.py return 'Hello, <name>!'.",
            "files": ["greet.py", "NOTES.txt"], "verify": ["check-greet"]}]}
```
```bat
harness.bat validate -C C:\harness\trial
harness.bat trust -C C:\harness\trial
harness.bat task claim GREET --agent claude-1 -C C:\harness\trial
```
The last command prints a `worktree:` folder and a `packet:` file. Copy the packet with
`type "PACKET_FILE" | clip`. Open a second Command Prompt, `cd /d "WORKTREE_FOLDER"`, run `claude`, paste, and add:
**"Do only step 1, do not commit, then stop."** Check `NOTES.txt` exists, then exit Claude. In the first window:
```bat
harness.bat task release GREET --agent claude-1 -C C:\harness\trial
harness.bat task claim GREET --agent codex-1 -C C:\harness\trial
```
Copy the **new** packet file the same way. In the second window run `codex` in the same worktree, paste, and add:
**"Continue from the files already here; do not redo finished steps. Commit when done."** Give Codex no other
history. Exit Codex, then:
```bat
harness.bat task complete GREET --agent codex-1 -C C:\harness\trial
harness.bat start -C C:\harness\trial
harness.bat status -C C:\harness\trial
type "WORKTREE_FOLDER\greet.py"
type "WORKTREE_FOLDER\NOTES.txt"
```
**Pass:** 2/2 accepted, `NOTES.txt` is the one Claude wrote, and `greet.py` does what the task says when you read it.

This is a controlled switch. It does **not** prove behaviour when a provider's usage limit is really reached.

## G. Record and decide
Keep: FINAL_SHA, the Python, Git, cryptography, Claude and Codex versions, the output of B, E and F, and
anything that was blocked or behaved oddly (including Smart App Control messages). Leave out passphrases and
tokens. Then decide whether to accept the restricted V2.0 release. Accepting and merging are yours alone.
