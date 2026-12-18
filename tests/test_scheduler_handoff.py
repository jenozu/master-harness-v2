from pathlib import Path

import pytest

from harness.handoff import HandoffError, validate_handoff
from harness.scheduler import Scheduler
from harness.store import StateStore


def test_scheduler_advances_independent_tasks(tmp_path):
    store = StateStore(tmp_path / "state.sqlite3")
    store.create_project("p", "p", str(tmp_path), {})
    store.add_task("A", "p", "phase", "a", "SCRIPT")
    store.add_task("B", "p", "phase", "b", "SCRIPT")
    assert Scheduler(store).eligible() == ["A", "B"]


def test_handoff_rejects_stale_generation(tmp_path):
    store = StateStore(tmp_path / "state.sqlite3")
    store.create_project("p", "p", str(tmp_path), {})
    store.add_task("A", "p", "phase", "a", "AGENT", state="READY")
    claim = store.claim("A", "agent", "session", "r", "b", str(tmp_path), "abc")
    data = {"schema_version": 1, "project_id": "p", "phase_id": "phase", "task_id": "A", "agent_id": "agent", "assignment_generation": claim["generation"] + 1, "status": "awaiting_verification", "repository": "r", "branch": "b", "worktree": str(tmp_path), "base_sha": "abc", "head_sha": "def", "changed_files": [], "evidence_ids": []}
    with pytest.raises(HandoffError, match="stale"):
        validate_handoff(store, data)
