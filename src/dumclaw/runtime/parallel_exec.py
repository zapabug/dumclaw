"""
Parallel Tool Execution for Dumclaw.

Runs independent tool calls in parallel using asyncio.
Based on DELTA's spawner.py pattern.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

MUTATING_SKILLS = frozenset(
    {
        "add_allowed_npub",
        "remove_allowed_npub",
        "set_admin_npub",
    }
)

READONLY_SKILLS = frozenset(
    {
        "send_dm",
        "post_note",
        "reply_dm",
        "memory_search",
        "memory_store",
        "list_allowed_npubs",
    }
)

DEFAULT_MAX_CONCURRENT = 5
DEFAULT_TIMEOUT = 30.0


@dataclass
class ToolCallTask:
    """A single tool call task."""

    name: str
    arguments: dict[str, Any] = field(default_factory=dict)
    status: str = "pending"
    result: str = ""
    error: str = ""
    execution_ms: float = 0


@dataclass
class ParallelResult:
    """Result from parallel tool execution."""

    tasks: list[ToolCallTask]
    all_success: bool
    partial_failure: bool


def can_parallelize(tool_calls: list[dict[str, Any]]) -> bool:
    """Check if tool calls can safely run in parallel.

    Rules:
    - 2+ calls required
    - All must be different tools
    - No multiple mutating skills
    """
    if len(tool_calls) < 2:
        return False

    names = [c.get("function", {}).get("name") or c.get("name", "") for c in tool_calls]

    if len(names) != len(set(names)):
        return False

    mutating = [n for n in names if n in MUTATING_SKILLS]
    if len(mutating) > 1:
        return False

    return True


async def execute_parallel(
    tool_calls: list[dict[str, Any]],
    executor_fn: Callable[..., Any],
    max_concurrent: int = DEFAULT_MAX_CONCURRENT,
    timeout: float = DEFAULT_TIMEOUT,
) -> ParallelResult:
    """Execute multiple tool calls in parallel.

    Args:
        tool_calls: List of {"name": "...", "arguments": {...}}
        executor_fn: Async function to execute a single skill
        max_concurrent: Maximum concurrent executions
        timeout: Per-task timeout in seconds

    Returns:
        ParallelResult with all task results
    """
    if not can_parallelize(tool_calls):
        return ParallelResult(
            tasks=[],
            all_success=False,
            partial_failure=True,
        )

    tasks = []
    for call in tool_calls:
        name = call.get("function", {}).get("name") or call.get("name", "")
        args = call.get("function", {}).get("arguments") or call.get("arguments", {})
        if isinstance(args, str):
            import json

            try:
                args = json.loads(args)
            except Exception:
                args = {}
        tasks.append(ToolCallTask(name=name, arguments=args))

    sem = asyncio.Semaphore(max_concurrent)

    async def execute_one(task: ToolCallTask) -> None:
        async with sem:
            task.status = "running"
            start = time.monotonic()

            try:
                result = await asyncio.wait_for(
                    executor_fn(task.name, **task.arguments),
                    timeout=timeout,
                )
                elapsed = (time.monotonic() - start) * 1000
                task.execution_ms = elapsed
                task.result = result.message if hasattr(result, "message") else str(result)
                task.status = "done" if getattr(result, "success", False) else "error"
                if not getattr(result, "success", False):
                    task.error = getattr(result, "error", "Unknown error")
            except TimeoutError:
                task.status = "error"
                task.error = f"Timeout after {timeout}s"
                task.execution_ms = (time.monotonic() - start) * 1000
            except Exception as e:
                task.status = "error"
                task.error = str(e)
                task.execution_ms = (time.monotonic() - start) * 1000

    await asyncio.gather(
        *[execute_one(t) for t in tasks],
        return_exceptions=True,
    )

    statuses = [t.status for t in tasks]
    all_success = all(s == "done" for s in statuses)
    partial_failure = any(s == "error" for s in statuses)

    return ParallelResult(
        tasks=tasks,
        all_success=all_success,
        partial_failure=partial_failure,
    )


def format_parallel_results(tasks: list[ToolCallTask]) -> str:
    """Format parallel task results for display."""
    lines = []
    for task in tasks:
        status = "✓" if task.status == "done" else "✗"
        preview = task.result[:100] + "..." if len(task.result) > 100 else task.result
        lines.append(f"{status} {task.name}: {preview or task.error}")
    return "\n".join(lines)
