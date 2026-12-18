from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import Handoff
from .store import StateStore


class HandoffError(ValueError):
    pass


def validate_handoff(store: StateStore, data: dict[str, Any]) -> Handoff:
    required = {"schema_version", "project_id", "phase_id", "task_id", "agent_id", "assignment_generation", "status", "repository", "branch", "worktree", "base_sha", "head_sha", "changed_files", "evidence_ids"}
    missing = sorted(required - data.keys())
    if missing:
        raise HandoffError(f"missing handoff fields: {', '.join(missing)}")
    if data["schema_version"] != 1:
        raise HandoffError("unsupported handoff schema")
    task = store.get_task(data["task_id"])
    if not task or task["project_id"] != data["project_id"]:
        raise HandoffError("unknown task or project mismatch")
    if task["generation"] != data["assignment_generation"]:
        raise HandoffError("stale assignment generation")
    for evidence_id in data.get("evidence_ids", []):
        if not store.conn.execute("SELECT 1 FROM evidence WHERE evidence_id=?", (evidence_id,)).fetchone():
            raise HandoffError(f"unknown evidence: {evidence_id}")
    if any(not isinstance(x, str) or Path(x).is_absolute() or ".." in Path(x).parts for x in data["changed_files"]):
        raise HandoffError("changed file escapes project scope")
    return Handoff(**data)


def write_handoff(path: str | Path, handoff: Handoff) -> None:
    Path(path).write_text(json.dumps(handoff.as_dict(), indent=2), encoding="utf-8")
