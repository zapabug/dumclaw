"""Tests for Dumclaw context capping."""

from dumclaw.runtime.context_cap import (
    TOOL_CONTEXT_MAX,
    cap_context,
    truncate_string,
)


class TestCapContext:
    """Tests for context capping."""

    def test_empty_context(self):
        result = cap_context([])
        assert result.messages == []
        assert result.truncated is False
        assert result.removed_count == 0

    def test_small_context_not_truncated(self):
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there"},
        ]
        result = cap_context(messages, max_chars=1000)
        assert len(result.messages) == 2
        assert result.truncated is False

    def test_large_context_truncated(self):
        large_content = "x" * 1000
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "tool", "content": large_content},
            {"role": "tool", "content": large_content},
            {"role": "tool", "content": large_content},
            {"role": "assistant", "content": "Done"},
        ]
        result = cap_context(messages, max_chars=1500)

        assert result.truncated is True
        assert result.removed_count >= 1
        assert "assistant" in [m.get("role") for m in result.messages]

    def test_user_messages_never_removed(self):
        messages = [
            {"role": "user", "content": "Important user message"},
            {"role": "tool", "content": "x" * 10000},
        ]
        result = cap_context(messages, max_chars=100)

        user_msgs = [m for m in result.messages if m.get("role") == "user"]
        assert len(user_msgs) == 1
        assert "Important user message" in user_msgs[0]["content"]

    def test_assistant_messages_never_removed(self):
        messages = [
            {"role": "assistant", "content": "Important assistant response"},
            {"role": "tool", "content": "x" * 10000},
        ]
        result = cap_context(messages, max_chars=100)

        assistant_msgs = [m for m in result.messages if m.get("role") == "assistant"]
        assert len(assistant_msgs) == 1


class TestTruncateString:
    """Tests for string truncation."""

    def test_short_string_unchanged(self):
        result = truncate_string("hello", 100)
        assert result == "hello"

    def test_long_string_truncated(self):
        result = truncate_string("hello world", 8)
        assert result == "hello..."

    def test_exact_length_unchanged(self):
        result = truncate_string("hello", 5)
        assert result == "hello"

    def test_very_short_limit(self):
        result = truncate_string("hello", 3)
        assert result == "hel"


class TestToolContextMax:
    """Tests for TOOL_CONTEXT_MAX constant."""

    def test_default_max_is_50k(self):
        assert TOOL_CONTEXT_MAX == 50000

    def test_cap_uses_default(self):
        messages = [
            {"role": "tool", "content": "x" * 60000},
        ]
        result = cap_context(messages)
        assert result.truncated is True
