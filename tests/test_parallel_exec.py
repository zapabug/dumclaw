"""Tests for Dumclaw parallel execution."""

from unittest.mock import AsyncMock

import pytest

from dumclaw.runtime.parallel_exec import (
    MUTATING_SKILLS,
    READONLY_SKILLS,
    ToolCallTask,
    can_parallelize,
    execute_parallel,
    format_parallel_results,
)


class TestCanParallelize:
    """Tests for parallel execution eligibility."""

    def test_single_call_not_parallelizable(self):
        result = can_parallelize([{"name": "send_dm", "arguments": {}}])
        assert result is False

    def test_empty_list_not_parallelizable(self):
        result = can_parallelize([])
        assert result is False

    def test_two_readonly_can_parallelize(self):
        calls = [
            {"name": "memory_search", "arguments": {"query": "test1"}},
            {"name": "send_dm", "arguments": {"message": "hi"}},
        ]
        result = can_parallelize(calls)
        assert result is True

    def test_multiple_mutating_not_parallelizable(self):
        calls = [
            {"name": "add_allowed_npub", "arguments": {"npub": "npub1..."}},
            {"name": "set_admin_npub", "arguments": {"npub": "npub2..."}},
        ]
        result = can_parallelize(calls)
        assert result is False

    def test_readonly_plus_mutating_can_parallelize(self):
        calls = [
            {"name": "memory_search", "arguments": {"query": "test"}},
            {"name": "set_admin_npub", "arguments": {"npub": "npub1..."}},
        ]
        result = can_parallelize(calls)
        assert result is True

    def test_function_format(self):
        calls = [
            {"function": {"name": "send_dm", "arguments": {"msg": "hi"}}},
            {"function": {"name": "post_note", "arguments": {"content": "hello"}}},
        ]
        result = can_parallelize(calls)
        assert result is True


class TestExecuteParallel:
    """Tests for parallel execution."""

    @pytest.mark.asyncio
    async def test_sequential_when_not_parallelizable(self):
        result = await execute_parallel(
            [{"name": "send_dm"}],
            lambda n, **a: AsyncMock(success=True, message="ok"),
        )
        assert result.all_success is False
        assert len(result.tasks) == 0

    @pytest.mark.asyncio
    async def test_parallel_execution(self):
        results = []

        async def mock_executor(name, **kwargs):
            from dumclaw.skills.base import SkillResult

            results.append(name)
            return SkillResult(success=True, message=f"{name} done")

        calls = [
            {"name": "task1", "arguments": {}},
            {"name": "task2", "arguments": {}},
        ]

        result = await execute_parallel(calls, mock_executor)

        assert result.all_success is True
        assert len(result.tasks) == 2
        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_timeout_handling(self):
        async def slow_executor(name, **kwargs):
            import asyncio

            await asyncio.sleep(10)
            from dumclaw.skills.base import SkillResult

            return SkillResult(success=True, message="ok")

        calls = [
            {"name": "slow_task", "arguments": {}},
            {"name": "memory_search", "arguments": {"query": "test"}},
        ]

        result = await execute_parallel(calls, slow_executor, timeout=0.1)

        assert len(result.tasks) == 2
        timeout_task = next(t for t in result.tasks if "slow" in t.name)
        assert timeout_task.status == "error"
        assert "Timeout" in timeout_task.error

    @pytest.mark.asyncio
    async def test_partial_failure(self):
        call_count = 0

        async def mixed_executor(name, **kwargs):
            nonlocal call_count
            call_count += 1
            from dumclaw.skills.base import SkillResult

            if name == "fail":
                return SkillResult(success=False, message="failed", error="test")
            return SkillResult(success=True, message="ok")

        calls = [
            {"name": "ok1", "arguments": {}},
            {"name": "fail", "arguments": {}},
            {"name": "ok2", "arguments": {}},
        ]

        result = await execute_parallel(calls, mixed_executor)

        assert result.partial_failure is True
        assert result.all_success is False


class TestFormatParallelResults:
    """Tests for result formatting."""

    def test_all_success(self):
        tasks = [
            ToolCallTask(name="task1", status="done", result="result1"),
            ToolCallTask(name="task2", status="done", result="result2"),
        ]
        output = format_parallel_results(tasks)
        assert "✓ task1" in output
        assert "✓ task2" in output

    def test_with_errors(self):
        tasks = [
            ToolCallTask(name="ok", status="done", result="good"),
            ToolCallTask(name="fail", status="error", error="failed"),
        ]
        output = format_parallel_results(tasks)
        assert "✓ ok" in output
        assert "✗ fail" in output

    def test_long_result_truncated(self):
        long_result = "x" * 150
        tasks = [
            ToolCallTask(name="task", status="done", result=long_result),
        ]
        output = format_parallel_results(tasks)
        assert "..." in output
        assert len(output) < 200


class TestSkillClassification:
    """Tests for skill classification."""

    def test_mutating_skills(self):
        assert "add_allowed_npub" in MUTATING_SKILLS
        assert "remove_allowed_npub" in MUTATING_SKILLS
        assert "set_admin_npub" in MUTATING_SKILLS

    def test_readonly_skills(self):
        assert "memory_search" in READONLY_SKILLS
        assert "send_dm" in READONLY_SKILLS
        assert "post_note" in READONLY_SKILLS
