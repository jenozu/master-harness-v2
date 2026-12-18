import sys
from pathlib import Path

import pytest

from harness.executor import CommandRegistry, LocalExecutor
from harness.models import CommandSpec
from harness.store import StateStore


def test_executor_captures_success_and_logs(tmp_path):
    store = StateStore(tmp_path / "state.sqlite3")
    spec = CommandSpec("ok", "success", (sys.executable, "-c", "print('hello')"), str(tmp_path))
    CommandRegistry(store).register(spec, approved=True)
    result = LocalExecutor(store, tmp_path / "evidence").run("ok", "fingerprint-a")
    assert result.status == "PASSED"
    assert "hello" in Path(result.stdout_path).read_text()
    assert store.conn.execute("SELECT COUNT(*) FROM evidence").fetchone()[0] == 1


def test_unapproved_command_is_refused(tmp_path):
    store = StateStore(tmp_path / "state.sqlite3")
    CommandRegistry(store).register(CommandSpec("no", "no", (sys.executable, "-c", "pass"), str(tmp_path)))
    with pytest.raises(PermissionError):
        LocalExecutor(store, tmp_path / "evidence").run("no")


def test_failure_and_timeout_are_truthful(tmp_path):
    store = StateStore(tmp_path / "state.sqlite3")
    registry = CommandRegistry(store)
    registry.register(CommandSpec("bad", "bad", (sys.executable, "-c", "raise SystemExit(4)"), str(tmp_path)), approved=True)
    registry.register(CommandSpec("slow", "slow", (sys.executable, "-c", "import time; time.sleep(2)"), str(tmp_path), timeout_seconds=0.05), approved=True)
    executor = LocalExecutor(store, tmp_path / "evidence")
    assert executor.run("bad").status == "FAILED"
    assert executor.run("slow").status == "INTERRUPTED"
