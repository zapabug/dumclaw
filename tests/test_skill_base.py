"""Tests for Dumclaw skill base classes (SkillScope, SkillResult, BaseSkill)."""

from dumclaw.skills.base import BaseSkill, SkillDefinition, SkillResult, SkillScope


class TestSkillScope:
    """Tests for SkillScope dataclass."""

    def test_default_modes(self):
        """Default scope includes all modes."""
        scope = SkillScope()
        assert "dum" in scope.modes
        assert "agent" in scope.modes
        assert "pro" in scope.modes

    def test_custom_modes(self):
        """Custom modes can be specified."""
        scope = SkillScope(modes={"dum"})
        assert scope.modes == {"dum"}
        assert "agent" not in scope.modes

    def test_default_category(self):
        """Default category is 'general'."""
        scope = SkillScope()
        assert scope.category == "general"

    def test_custom_category(self):
        """Custom category can be specified."""
        scope = SkillScope(category="nostr")
        assert scope.category == "nostr"

    def test_user_enabled_default(self):
        """User enabled defaults to True."""
        scope = SkillScope()
        assert scope.user_enabled is True

    def test_requires_confirmation_default(self):
        """Requires confirmation defaults to False."""
        scope = SkillScope()
        assert scope.requires_confirmation is False


class TestSkillResult:
    """Tests for SkillResult dataclass."""

    def test_success_result(self):
        """Create a successful result."""
        result = SkillResult(success=True, message="Done")
        assert result.success is True
        assert result.message == "Done"
        assert result.error is None

    def test_failure_result(self):
        """Create a failed result."""
        result = SkillResult(success=False, message="Failed", error="not_found")
        assert result.success is False
        assert result.error == "not_found"

    def test_result_with_data(self):
        """Result can include data."""
        result = SkillResult(
            success=True,
            message="OK",
            data={"key": "value"},
        )
        assert result.data == {"key": "value"}

    def test_result_default_data(self):
        """Data defaults to empty dict."""
        result = SkillResult(success=True, message="OK")
        assert result.data == {}


class TestSkillDefinition:
    """Tests for SkillDefinition dataclass."""

    def test_to_openai_format(self):
        """Convert to OpenAI tool format."""
        definition = SkillDefinition(
            name="test_tool",
            description="A test tool",
            parameters={
                "query": {"type": "string", "description": "Search query"},
            },
            required=["query"],
        )

        openai = definition.to_openai_format()

        assert openai["type"] == "function"
        assert openai["function"]["name"] == "test_tool"
        assert openai["function"]["description"] == "A test tool"
        assert "query" in openai["function"]["parameters"]["properties"]
        assert "query" in openai["function"]["parameters"]["required"]

    def test_to_openai_format_empty_params(self):
        """Empty parameters is OK."""
        definition = SkillDefinition(
            name="no_params",
            description="No parameters",
            parameters={},
            required=[],
        )

        openai = definition.to_openai_format()
        assert openai["function"]["parameters"]["properties"] == {}
        assert openai["function"]["parameters"]["required"] == []


class TestBaseSkill:
    """Tests for BaseSkill abstract class."""

    def test_abstract_methods(self):
        """BaseSkill requires name and description properties."""

        class MinimalSkill(BaseSkill):
            @property
            def name(self) -> str:
                return "minimal"

            @property
            def description(self) -> str:
                return "A minimal skill"

            async def execute(self, **kwargs):
                return SkillResult(success=True, message="OK")

        skill = MinimalSkill()
        assert skill.name == "minimal"
        assert skill.description == "A minimal skill"

    def test_get_definition(self):
        """Get skill definition."""

        class DefinedSkill(BaseSkill):
            @property
            def name(self) -> str:
                return "defined"

            @property
            def description(self) -> str:
                return "Has definition"

            def get_parameters(self):
                return {"arg1": {"type": "string"}}

            def get_required_params(self):
                return ["arg1"]

            async def execute(self, **kwargs):
                return SkillResult(success=True, message="OK")

        skill = DefinedSkill()
        definition = skill.get_definition()

        assert definition.name == "defined"
        assert definition.required == ["arg1"]

    def test_to_tool_definition(self):
        """to_tool_definition delegates to get_definition."""

        class ToolSkill(BaseSkill):
            @property
            def name(self) -> str:
                return "tool_skill"

            @property
            def description(self) -> str:
                return "Tool skill"

            async def execute(self, **kwargs):
                return SkillResult(success=True, message="OK")

        skill = ToolSkill()
        tool_def = skill.to_tool_definition()

        assert tool_def["type"] == "function"
        assert tool_def["function"]["name"] == "tool_skill"

    def test_admin_only_default(self):
        """admin_only defaults to False."""

        class RegularSkill(BaseSkill):
            @property
            def name(self) -> str:
                return "regular"

            @property
            def description(self) -> str:
                return "Regular skill"

            async def execute(self, **kwargs):
                return SkillResult(success=True, message="OK")

        skill = RegularSkill()
        assert skill.admin_only is False

    def test_scope_property(self):
        """scope property returns SkillScope."""

        class ScopedSkill(BaseSkill):
            @property
            def name(self) -> str:
                return "scoped"

            @property
            def description(self) -> str:
                return "Scoped skill"

            async def execute(self, **kwargs):
                return SkillResult(success=True, message="OK")

        skill = ScopedSkill()
        scope = skill.scope

        assert isinstance(scope, SkillScope)
        assert "dum" in scope.modes
