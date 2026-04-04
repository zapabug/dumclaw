"""
Context Capping for Dumclaw.

Caps total tool context to prevent token overflow.
Based on DELTA's agent_loop.py context capping pattern.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

TOOL_CONTEXT_MAX = 50_000


@dataclass
class CappedContext:
    """Context that has been capped to maximum size."""

    messages: list[dict[str, Any]]
    truncated: bool = False
    removed_count: int = 0


def cap_context(
    messages: list[dict[str, Any]],
    max_chars: int = TOOL_CONTEXT_MAX,
) -> CappedContext:
    """Cap context to maximum character limit.

    Removes oldest tool results first when exceeding limit.

    Args:
        messages: List of message dicts
        max_chars: Maximum characters allowed

    Returns:
        CappedContext with truncated messages
    """
    if not messages:
        return CappedContext(messages=[])

    total_chars = sum(len(str(m.get("content", ""))) for m in messages)

    if total_chars <= max_chars:
        return CappedContext(messages=messages)

    result = []
    removed = 0
    current_chars = 0

    for msg in messages:
        if msg.get("role") == "tool":
            msg_chars = len(str(msg.get("content", "")))
            if current_chars + msg_chars <= max_chars:
                result.append(msg)
                current_chars += msg_chars
            else:
                removed += 1
        else:
            result.append(msg)
            current_chars += len(str(msg.get("content", "")))

    return CappedContext(
        messages=result,
        truncated=True,
        removed_count=removed,
    )


def truncate_string(s: str, max_length: int) -> str:
    """Truncate string to max length with ellipsis."""
    if max_length <= 3:
        return s[:max_length] if len(s) > max_length else s
    if len(s) <= max_length:
        return s
    return s[: max_length - 3] + "..."
