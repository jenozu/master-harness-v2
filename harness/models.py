from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class TaskState(StrEnum):
    PLANNED = "PLANNED"
    READY = "READY"
    CLAIMED = "CLAIMED"
    RUNNING = "RUNNING"
    IMPLEMENTED = "IMPLEMENTED"
    AWAITING_VERIFICATION = "AWAITING_VERIFICATION"
    VERIFYING = "VERIFYING"
    VERIFIED = "VERIFIED"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    ACCEPTED = "ACCEPTED"
    COMPLETED = "COMPLETED"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    INTERRUPTED = "INTERRUPTED"
    CANCELLED = "CANCELLED"


class ExecutionType(StrEnum):
    SCRIPT = "SCRIPT"
    AGENT = "AGENT"
    REVIEW = "REVIEW"
    HYBRID = "HYBRID"
    HUMAN = "HUMAN"


@dataclass(frozen=True)
class CommandSpec:
    command_id: str
    purpose: str
    argv: tuple[str, ...]
    cwd: str
    timeout_seconds: float = 300
    expected_exit_codes: tuple[int, ...] = (0,)
    modifies_files: bool = False
    requires_network: bool = False
    requires_credentials: bool = False
    resource_class: str = "local"
    retry_limit: int = 0


@dataclass
class ExecutionResult:
    run_id: str
    command_id: str
    status: str
    exit_code: int | None
    started_at: str
    completed_at: str
    stdout_path: str
    stderr_path: str
    evidence_hash: str
    reused: bool = False
    error_class: str | None = None
    summary: str = ""


@dataclass
class Handoff:
    schema_version: int
    project_id: str
    phase_id: str
    task_id: str
    agent_id: str
    assignment_generation: int
    status: str
    repository: str
    branch: str
    worktree: str
    base_sha: str
    head_sha: str
    changed_files: list[str] = field(default_factory=list)
    evidence_ids: list[str] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    recommended_next_tasks: list[str] = field(default_factory=list)
    requires_human: bool = False

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()
