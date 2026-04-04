"""Task management skills for Dumclaw."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from .base import BaseSkill, SkillResult, SkillScope

if TYPE_CHECKING:
    pass


TASKS_FILE = Path.home() / ".dumclaw" / "tasks.json"


def _ensure_tasks_dir() -> None:
    TASKS_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not TASKS_FILE.exists():
        TASKS_FILE.write_text("[]", encoding="utf-8")


def _load_tasks() -> list[dict[str, Any]]:
    _ensure_tasks_dir()
    try:
        return cast(list[dict[str, Any]], json.loads(TASKS_FILE.read_text(encoding="utf-8")))
    except json.JSONDecodeError:
        return []


def _save_tasks(tasks: list[dict[str, Any]]) -> None:
    _ensure_tasks_dir()
    TASKS_FILE.write_text(json.dumps(tasks, indent=2, ensure_ascii=False), encoding="utf-8")


def _format_task(t: dict[str, Any]) -> str:
    icon = {"todo": "[ ]", "done": "[x]"}.get(t.get("status", "todo"), "[?]")
    title = t.get("title", "")
    task_id = t.get("id", "?")
    due = t.get("due", "")
    due_str = f" | due: {due}" if due else ""
    return f"{icon} {title} (id:{task_id}){due_str}"


class TasksListSkill(BaseSkill):
    @property
    def name(self) -> str:
        return "tasks_list"

    @property
    def description(self) -> str:
        return "List all tasks, optionally filtered by status"

    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"dum", "agent", "pro"}, category="tasks")

    async def execute(self, status: str = "todo", **kwargs: Any) -> SkillResult:
        try:
            tasks = _load_tasks()
            if status != "all":
                tasks = [t for t in tasks if t.get("status") == status]

            if not tasks:
                return SkillResult(success=True, message=f"No {status} tasks.")

            lines = [_format_task(t) for t in tasks]
            return SkillResult(success=True, message="\n".join(lines))
        except Exception as e:
            return SkillResult(success=False, message=f"Error listing tasks: {e}")


class TasksAddSkill(BaseSkill):
    @property
    def name(self) -> str:
        return "tasks_add"

    @property
    def description(self) -> str:
        return "Add a new task"

    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"dum", "agent", "pro"}, category="tasks")

    async def execute(  # type: ignore[override]
        self, title: str, due: str = "", priority: str = "medium", **kwargs: Any
    ) -> SkillResult:
        if not title:
            return SkillResult(success=False, message="Title is required")

        try:
            tasks = _load_tasks()
            task_id = uuid.uuid4().hex[:8]
            task = {
                "id": task_id,
                "title": title,
                "status": "todo",
                "due": due or "",
                "priority": priority if priority in ("low", "medium", "high") else "medium",
                "created": datetime.now().isoformat(timespec="seconds"),
            }
            tasks.append(task)
            _save_tasks(tasks)
            return SkillResult(success=True, message=f"Task created: {task_id}")
        except Exception as e:
            return SkillResult(success=False, message=f"Error adding task: {e}")


class TasksDoneSkill(BaseSkill):
    @property
    def name(self) -> str:
        return "tasks_done"

    @property
    def description(self) -> str:
        return "Mark a task as done"

    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"dum", "agent", "pro"}, category="tasks")

    async def execute(self, task_id: str, **kwargs: Any) -> SkillResult:  # type: ignore[override]
        if not task_id:
            return SkillResult(success=False, message="Task ID is required")

        try:
            tasks = _load_tasks()
            found = False
            for task in tasks:
                if task.get("id") == task_id:
                    task["status"] = "done"
                    task["completed"] = datetime.now().isoformat(timespec="seconds")
                    found = True
                    break

            if not found:
                return SkillResult(success=False, message=f"Task not found: {task_id}")

            _save_tasks(tasks)
            return SkillResult(success=True, message=f"Task {task_id} marked as done")
        except Exception as e:
            return SkillResult(success=False, message=f"Error updating task: {e}")


class TasksDeleteSkill(BaseSkill):
    @property
    def name(self) -> str:
        return "tasks_delete"

    @property
    def description(self) -> str:
        return "Delete a task"

    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"dum", "agent", "pro"}, category="tasks")

    async def execute(self, task_id: str, **kwargs: Any) -> SkillResult:  # type: ignore[override]
        if not task_id:
            return SkillResult(success=False, message="Task ID is required")

        try:
            tasks = _load_tasks()
            original_count = len(tasks)
            tasks = [t for t in tasks if t.get("id") != task_id]

            if len(tasks) == original_count:
                return SkillResult(success=False, message=f"Task not found: {task_id}")

            _save_tasks(tasks)
            return SkillResult(success=True, message=f"Task {task_id} deleted")
        except Exception as e:
            return SkillResult(success=False, message=f"Error deleting task: {e}")


def get_tasks_list_skill() -> TasksListSkill:
    return TasksListSkill()


def get_tasks_add_skill() -> TasksAddSkill:
    return TasksAddSkill()


def get_tasks_done_skill() -> TasksDoneSkill:
    return TasksDoneSkill()


def get_tasks_delete_skill() -> TasksDeleteSkill:
    return TasksDeleteSkill()
