from __future__ import annotations

from .models import TaskState
from .store import StateStore


class Scheduler:
    def __init__(self, store: StateStore):
        self.store = store

    def refresh_ready(self) -> list[str]:
        ready: list[str] = []
        for task in self.store.list_tasks():
            if task["state"] in (TaskState.PLANNED, TaskState.INTERRUPTED) and self.store.dependencies_satisfied(task["task_id"]):
                self.store.set_state(task["task_id"], TaskState.READY)
                ready.append(task["task_id"])
        return ready

    def eligible(self) -> list[str]:
        self.refresh_ready()
        return [t["task_id"] for t in self.store.list_tasks() if t["state"] == TaskState.READY]

    def completion_ready(self) -> bool:
        tasks = self.store.list_tasks()
        return bool(tasks) and all(t["state"] == TaskState.COMPLETED for t in tasks)
