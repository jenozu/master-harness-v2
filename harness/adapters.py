from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class AssignmentPacket:
    task_id: str
    project_id: str
    objective: str
    scope: list[str]
    acceptance: list[str]
    starting_checkpoint: str
    safety_constraints: list[str]


class AgentAdapter:
    name = "base"

    def capabilities(self) -> dict[str, Any]:
        return {"automated": False, "handoff": True, "cancellation": False}

    def submit(self, packet: AssignmentPacket) -> str:
        raise NotImplementedError


class MockAgentAdapter(AgentAdapter):
    name = "mock"

    def capabilities(self) -> dict[str, Any]:
        return {"automated": True, "handoff": True, "cancellation": True}

    def submit(self, packet: AssignmentPacket) -> str:
        return f"mock-session:{packet.project_id}:{packet.task_id}"
