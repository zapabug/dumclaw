"""Tests for dum_parser module."""

from dumclaw.runtime.parsers.dum_parser import DumOutputParser


class TestDumOutputParser:
    def setup_method(self):
        self.parser = DumOutputParser()

    def test_parse_direct_json(self):
        text = '{"action": "dm", "message": "hello"}'
        result = self.parser.parse(text)
        assert result == {"action": "dm", "message": "hello"}

    def test_parse_json_with_whitespace(self):
        text = '  {"action": "post", "content": "hello"}  '
        result = self.parser.parse(text)
        assert result == {"action": "post", "content": "hello"}

    def test_parse_json_in_markdown_block(self):
        text = '```json\n{"action": "dm", "message": "hi"}\n```'
        result = self.parser.parse(text)
        assert result == {"action": "dm", "message": "hi"}

    def test_parse_json_in_markdown_block_no_lang(self):
        text = '```\n{"action": "reply"}\n```'
        result = self.parser.parse(text)
        assert result == {"action": "reply"}

    def test_parse_finds_json_in_text(self):
        text = 'Here is my action: {"action": "dm"} and more text'
        result = self.parser.parse(text)
        assert result == {"action": "dm"}

    def test_parse_empty_string(self):
        result = self.parser.parse("")
        assert result is None

    def test_parse_none(self):
        result = self.parser.parse(None)
        assert result is None

    def test_parse_invalid_json(self):
        result = self.parser.parse("not json at all")
        assert result is None

    def test_validate_valid_dm(self):
        data = {"action": "dm", "message": "hello"}
        valid, error = self.parser.validate(data)
        assert valid is True
        assert error is None

    def test_validate_valid_post(self):
        data = {"action": "post", "content": "hello"}
        valid, error = self.parser.validate(data)
        assert valid is True
        assert error is None

    def test_validate_valid_reply(self):
        data = {"action": "reply", "event_id": "abc123"}
        valid, error = self.parser.validate(data)
        assert valid is True
        assert error is None

    def test_validate_missing_action(self):
        data = {"message": "hello"}
        valid, error = self.parser.validate(data)
        assert valid is False
        assert "action" in error.lower()

    def test_validate_invalid_action(self):
        data = {"action": "invalid", "message": "hello"}
        valid, error = self.parser.validate(data)
        assert valid is False
        assert "invalid" in error.lower()

    def test_validate_dm_missing_message(self):
        data = {"action": "dm"}
        valid, error = self.parser.validate(data)
        assert valid is False
        assert "message" in error.lower()

    def test_validate_post_missing_content(self):
        data = {"action": "post"}
        valid, error = self.parser.validate(data)
        assert valid is False
        assert "content" in error.lower()
