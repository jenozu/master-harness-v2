from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from harness.store import StateStore


def make_store(tmp_path: Path) -> StateStore:
    store = StateStore(tmp_path / "state.sqlite3")
    store.create_project("p", "demo", str(tmp_path), {})
    return store


def test_atomic_claim_allows_only_one_worker(tmp_path):
    store = make_store(tmp_path)
    store.add_task("T1", "p", "phase", "work", "AGENT", state="READY")

    def claim(agent):
        try:
            return store.claim("T1", agent, f"s-{agent}", "r", f"b-{agent}", str(tmp_path / agent), "abc")
        except RuntimeError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(claim, ["a", "b"]))
    assert sum(x is not None for x in results) == 1
    assert store.get_task("T1")["state"] == "CLAIMED"


def test_dependencies_block_until_verified(tmp_path):
    store = make_store(tmp_path)
    store.add_task("A", "p", "phase", "a", "SCRIPT", state="READY")
    store.add_task("B", "p", "phase", "b", "SCRIPT")
    store.add_dependency("B", "A")
    with pytest.raises(RuntimeError):
        store.claim("B", "agent", "session", "r", "b", str(tmp_path), "abc")
    store.set_state("A", "VERIFIED")
    claim = store.claim("B", "agent", "session", "r", "b", str(tmp_path), "abc")
    assert claim["generation"] == 1


def test_expired_claim_becomes_interrupted(tmp_path):
    store = make_store(tmp_path)
    store.add_task("T1", "p", "phase", "work", "AGENT", state="READY")
    store.claim("T1", "a", "s", "r", "b", str(tmp_path), "abc", lease_seconds=-1)
    assert store.recover_expired() == 1
    assert store.get_task("T1")["state"] == "INTERRUPTED"


def test_snapshot_contains_auditable_state(tmp_path):
    store = make_store(tmp_path)
    store.add_task("T1", "p", "phase", "work", "SCRIPT")
    snapshot = store.snapshot()
    assert snapshot["projects"][0]["project_id"] == "p"
    assert any(event["event_type"] == "task.created" for event in snapshot["events"])
