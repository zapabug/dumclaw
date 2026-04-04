"""Tests for Dumclaw skills registry and execution."""


import pytest

from dumclaw.skills import (
    BaseSkill,
    SkillResult,
    SkillScope,
    execute_skill,
    get_all_skills,
    get_skill,
    get_skills_by_category,
    get_skills_for_mode,
    initialize_skills,
    register_skill,
)


class DummySkill(BaseSkill):
    """Test skill for registry tests."""

    def __init__(
        self, name: str = "dummy", category: str = "general", modes: set[str] | None = None
    ):
        self._name = name
        self._category = category
        self._modes = modes or {"dum", "agent", "pro"}

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return f"Test skill: {self._name}"

    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes=self._modes, category=self._category)

    async def execute(self, **kwargs) -> SkillResult:
        return SkillResult(success=True, message=f"Executed {self._name}")


@pytest.fixture(autouse=True)
def clean_registry():
    """Clean skills registry before each test."""
    from dumclaw.skills import SKILLS_REGISTRY

    original = SKILLS_REGISTRY.copy()
    SKILLS_REGISTRY.clear()
    yield
    SKILLS_REGISTRY.clear()
    SKILLS_REGISTRY.update(original)


class TestSkillRegistry:
    """Tests for skills registry operations."""

    def test_register_skill(self):
        """Register a skill in the registry."""
        skill = DummySkill("test_register")
        register_skill(skill)
        assert "test_register" in get_all_sk_names()

    def test_get_skill(self):
        """Get a registered skill by name."""
        skill = DummySkill("test_get")
        register_skill(skill)
        retrieved = get_skill("test_get")
        assert retrieved is not None
        assert retrieved.name == "test_get"

    def test_get_nonexistent(self):
        """Getting nonexistent skill returns None."""
        result = get_skill("does_not_exist")
        assert result is None

    def test_get_all_skills(self):
        """Get all registered skills."""
        register_skill(DummySkill("skill1"))
        register_skill(DummySkill("skill2"))
        all_skills = get_all_skills()
        assert len(all_skills) == 2
        names = [s.name for s in all_skills]
        assert "skill1" in names
        assert "skill2" in names

    def test_get_skills_for_mode(self):
        """Filter skills by mode."""
        skill_dum = DummySkill("dum_only", modes={"dum"})
        skill_all = DummySkill("all_modes", modes={"dum", "agent", "pro"})

        register_skill(skill_dum)
        register_skill(skill_all)

        dum_skills = get_skills_for_mode("dum")
        agent_skills = get_skills_for_mode("agent")

        assert any(s.name == "dum_only" for s in dum_skills)
        assert any(s.name == "all_modes" for s in dum_skills)
        assert not any(s.name == "dum_only" for s in agent_skills)

    def test_get_skills_by_category(self):
        """Filter skills by category."""
        register_skill(DummySkill("nostr_dm", category="nostr"))
        register_skill(DummySkill("nostr_post", category="nostr"))
        register_skill(DummySkill("memory_search", category="memory"))

        nostr_skills = get_skills_by_category("nostr")
        memory_skills = get_skills_by_category("memory")

        assert len(nostr_skills) == 2
        assert len(memory_skills) == 1
        assert nostr_skills[0].name.startswith("nostr_")

    def test_get_skill_names(self):
        """Get skill names as list."""
        register_skill(DummySkill("one"))
        register_skill(DummySkill("two"))
        names = [s.name for s in get_all_skills()]
        assert "one" in names
        assert "two" in names


def get_all_sk_names():
    """Helper to get skill names from registry."""
    from dumclaw.skills import SKILLS_REGISTRY

    return SKILLS_REGISTRY.keys()


class TestSkillExecution:
    """Tests for skill execution."""

    @pytest.mark.asyncio
    async def test_execute_skill_success(self):
        """Successful skill execution."""
        skill = DummySkill("exec_success")
        register_skill(skill)

        result = await execute_skill("exec_success")
        assert result.success is True
        assert "exec_success" in result.message

    @pytest.mark.asyncio
    async def test_execute_nonexistent(self):
        """Executing nonexistent skill returns error."""
        result = await execute_skill("does_not_exist")
        assert result.success is False
        assert "not found" in result.message.lower()

    @pytest.mark.asyncio
    async def test_execute_with_args(self):
        """Skill receives arguments."""

        class ArgsSkill(BaseSkill):
            @property
            def name(self) -> str:
                return "args_skill"

            @property
            def description(self) -> str:
                return "Skill that returns its args"

            async def execute(self, **kwargs) -> SkillResult:
                return SkillResult(success=True, message=f"Got: {kwargs}")

        register_skill(ArgsSkill())
        result = await execute_skill("args_skill", foo="bar", count=42)
        assert result.success is True


class TestRetryLogic:
    """Tests for retry logic in skill execution (Phase 2.1 from DELTA)."""

    @pytest.mark.asyncio
    async def test_retry_on_failure(self):
        """Failed skill call should be retried."""
        call_count = 0

        class FlakySkill(BaseSkill):
            @property
            def name(self) -> str:
                return "flaky_skill"

            @property
            def description(self) -> str:
                return "Sometimes fails"

            async def execute(self, **kwargs) -> SkillResult:
                nonlocal call_count
                call_count += 1
                if call_count <= 1:
                    raise ConnectionError("timeout")
                return SkillResult(success=True, message="Succeeded on retry")

        register_skill(FlakySkill())
        result = await execute_skill("flaky_skill", max_retries=2)

        assert result.success is True
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_no_retry_on_success(self):
        """Successful skill call should not be retried."""
        call_count = 0

        class GoodSkill(BaseSkill):
            @property
            def name(self) -> str:
                return "good_skill"

            @property
            def description(self) -> str:
                return "Always succeeds"

            async def execute(self, **kwargs) -> SkillResult:
                nonlocal call_count
                call_count += 1
                return SkillResult(success=True, message="Success")

        register_skill(GoodSkill())
        result = await execute_skill("good_skill", max_retries=2)

        assert result.success is True
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_max_retries_exceeded(self):
        """Should fail after max retries."""

        class AlwaysFailSkill(BaseSkill):
            @property
            def name(self) -> str:
                return "always_fail"

            @property
            def description(self) -> str:
                return "Always fails"

            async def execute(self, **kwargs) -> SkillResult:
                return SkillResult(success=False, message="Failed")

        register_skill(AlwaysFailSkill())
        result = await execute_skill("always_fail", max_retries=2)

        assert result.success is False

    @pytest.mark.asyncio
    async def test_default_retries(self):
        """Default max_retries should be 2."""
        call_count = 0

        class FailOnceSkill(BaseSkill):
            @property
            def name(self) -> str:
                return "fail_once"

            @property
            def description(self) -> str:
                return "Fails once then succeeds"

            async def execute(self, **kwargs) -> SkillResult:
                nonlocal call_count
                call_count += 1
                if call_count == 1:
                    raise RuntimeError("fail")
                return SkillResult(success=True, message="OK")

        register_skill(FailOnceSkill())
        result = await execute_skill("fail_once")

        assert result.success is True
        assert call_count == 2


class TestInitializeSkills:
    """Tests for skill initialization."""

    def test_initialize_registers_all_skills(self):
        """initialize_skills registers all built-in skills."""
        from dumclaw.skills import SKILLS_REGISTRY

        before = len(SKILLS_REGISTRY)
        initialize_skills()
        after = len(SKILLS_REGISTRY)

        assert after > before
        assert "send_dm" in SKILLS_REGISTRY
        assert "post_note" in SKILLS_REGISTRY
