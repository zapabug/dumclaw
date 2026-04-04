"""Tests for Dum mode parser."""


from dumclaw.runtime.parsers.dum_parser import DumOutputParser


class TestDumOutputParser:
    """Tests for DumOutputParser."""

    def test_parse_simple_json(self):
        """Test parsing simple JSON."""
        parser = DumOutputParser()
        result = parser.parse('{"action": "dm", "message": "hello"}')

        assert result is not None
        assert result["action"] == "dm"
        assert result["message"] == "hello"

    def test_parse_json_with_newlines(self):
        """Test parsing JSON with newlines."""
        parser = DumOutputParser()
        result = parser.parse('{"action": "dm", "contact": "alice", "message": "hi there"}')

        assert result is not None
        assert result["action"] == "dm"

    def test_parse_markdown_code_block(self):
        """Test parsing JSON in markdown code block."""
        parser = DumOutputParser()
        result = parser.parse('```json\n{"action": "post", "content": "hello world"}\n```')

        assert result is not None
        assert result["action"] == "post"
        assert result["content"] == "hello world"

    def test_parse_inline_json(self):
        """Test parsing JSON inline in text."""
        parser = DumOutputParser()
        result = parser.parse(
            'Here is my action: {"action": "reply", "message": "thanks"} and more text'
        )

        assert result is not None
        assert result["action"] == "reply"

    def test_parse_invalid_json(self):
        """Test parsing invalid JSON returns None."""
        parser = DumOutputParser()
        result = parser.parse("not valid json at all")

        assert result is None

    def test_parse_empty_string(self):
        """Test parsing empty string returns None."""
        parser = DumOutputParser()
        result = parser.parse("")

        assert result is None

    def test_validate_valid_dm(self):
        """Test validating valid DM action."""
        parser = DumOutputParser()
        data = {"action": "dm", "message": "hello"}
        valid, error = parser.validate(data)

        assert valid is True
        assert error is None

    def test_validate_valid_post(self):
        """Test validating valid post action."""
        parser = DumOutputParser()
        data = {"action": "post", "content": "hello world"}
        valid, error = parser.validate(data)

        assert valid is True
        assert error is None

    def test_validate_valid_reply(self):
        """Test validating valid reply action."""
        parser = DumOutputParser()
        data = {"action": "reply", "message": "thanks"}
        valid, error = parser.validate(data)

        assert valid is True
        assert error is None

    def test_validate_missing_action(self):
        """Test validating missing action field."""
        parser = DumOutputParser()
        data = {"message": "hello"}
        valid, error = parser.validate(data)

        assert valid is False
        assert "action" in error.lower()

    def test_validate_invalid_action(self):
        """Test validating invalid action."""
        parser = DumOutputParser()
        data = {"action": "invalid", "message": "hello"}
        valid, error = parser.validate(data)

        assert valid is False
        assert "invalid" in error.lower()

    def test_validate_dm_missing_message(self):
        """Test validating DM without message."""
        parser = DumOutputParser()
        data = {"action": "dm"}
        valid, error = parser.validate(data)

        assert valid is False
        assert "message" in error.lower()

    def test_validate_post_missing_content(self):
        """Test validating post without content."""
        parser = DumOutputParser()
        data = {"action": "post"}
        valid, error = parser.validate(data)

        assert valid is False
        assert "content" in error.lower()
