"""Tests for Dumclaw task management skills."""

import tempfile
from pathlib import Path

import pytest

from dumclaw.skills.tasks import (
    TasksAddSkill,
    TasksDeleteSkill,
    TasksDoneSkill,
    TasksListSkill,
    _format_task,
    _save_tasks,
)


@pytest.fixture
def temp_tasks_file(monkeypatch):
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        temp_path = Path(f.name)
    monkeypatch.setattr("dumclaw.skills.tasks.TASKS_FILE", temp_path)
    yield temp_path
    temp_path.unlink(missing_ok=True)


class TestTaskSkills:
    """Tests for task skills."""

    def test_tasks_list_registered(self):
        from dumclaw.skills import get_skill

        skill = get_skill("tasks_list")
        assert skill is not None
        assert skill.name == "tasks_list"

    def test_tasks_add_registered(self):
        from dumclaw.skills import get_skill

        skill = get_skill("tasks_add")
        assert skill is not None

    def test_tasks_done_registered(self):
        from dumclaw.skills import get_skill

        skill = get_skill("tasks_done")
        assert skill is not None

    def test_tasks_delete_registered(self):
        from dumclaw.skills import get_skill

        skill = get_skill("tasks_delete")
        assert skill is not None


class TestTasksListSkill:
    """Tests for tasks_list skill."""

    @pytest.mark.asyncio
    async def test_list_empty_tasks(self, temp_tasks_file):
        skill = TasksListSkill()
        result = await skill.execute()
        assert result.success is True
        assert "No" in result.message

    @pytest.mark.asyncio
    async def test_list_with_tasks(self, temp_tasks_file):
        _save_tasks([{"id": "abc123", "title": "Test task", "status": "todo"}])
        skill = TasksListSkill()
        result = await skill.execute()
        assert result.success is True
        assert "Test task" in result.message


class TestTasksAddSkill:
    """Tests for tasks_add skill."""

    @pytest.mark.asyncio
    async def test_add_task_success(self, temp_tasks_file):
        skill = TasksAddSkill()
        result = await skill.execute(title="New task")
        assert result.success is True
        assert "created" in result.message.lower()

    @pytest.mark.asyncio
    async def test_add_task_without_title(self, temp_tasks_file):
        skill = TasksAddSkill()
        result = await skill.execute(title="")
        assert result.success is False
        assert "required" in result.message.lower()

    @pytest.mark.asyncio
    async def test_add_task_with_priority(self, temp_tasks_file):
        skill = TasksAddSkill()
        result = await skill.execute(title="Important", priority="high")
        assert result.success is True


class TestTasksDoneSkill:
    """Tests for tasks_done skill."""

    @pytest.mark.asyncio
    async def test_mark_done_success(self, temp_tasks_file):
        _save_tasks([{"id": "abc123", "title": "Test task", "status": "todo"}])
        skill = TasksDoneSkill()
        result = await skill.execute(task_id="abc123")
        assert result.success is True
        assert "done" in result.message.lower()

    @pytest.mark.asyncio
    async def test_mark_done_not_found(self, temp_tasks_file):
        skill = TasksDoneSkill()
        result = await skill.execute(task_id="nonexistent")
        assert result.success is False


class TestTasksDeleteSkill:
    """Tests for tasks_delete skill."""

    @pytest.mark.asyncio
    async def test_delete_success(self, temp_tasks_file):
        _save_tasks([{"id": "abc123", "title": "Test task", "status": "todo"}])
        skill = TasksDeleteSkill()
        result = await skill.execute(task_id="abc123")
        assert result.success is True

    @pytest.mark.asyncio
    async def test_delete_not_found(self, temp_tasks_file):
        skill = TasksDeleteSkill()
        result = await skill.execute(task_id="nonexistent")
        assert result.success is False


class TestFormatTask:
    """Tests for task formatting."""

    def test_format_todo(self):
        task = {"id": "123", "title": "Test", "status": "todo"}
        result = _format_task(task)
        assert "[ ]" in result
        assert "Test" in result
        assert "123" in result

    def test_format_done(self):
        task = {"id": "123", "title": "Done task", "status": "done"}
        result = _format_task(task)
        assert "[x]" in result

    def test_format_with_due(self):
        task = {"id": "123", "title": "Due task", "status": "todo", "due": "2026-03-15"}
        result = _format_task(task)
        assert "due: 2026-03-15" in result
