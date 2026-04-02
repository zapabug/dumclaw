"""Tests for skill_scope module."""

from dumclaw.skills.base import SkillScope


class TestSkillScope:
    def test_default_values(self):
        scope = SkillScope()
        assert "dum" in scope.modes
        assert "agent" in scope.modes
        assert "pro" in scope.modes
        assert scope.user_enabled is True
        assert scope.requires_confirmation is False

    def test_custom_modes(self):
        scope = SkillScope(modes={"dum", "agent"})
        assert "dum" in scope.modes
        assert "agent" in scope.modes
        assert "pro" not in scope.modes

    def test_user_disabled(self):
        scope = SkillScope(user_enabled=False)
        assert scope.user_enabled is False

    def test_requires_confirmation(self):
        scope = SkillScope(requires_confirmation=True)
        assert scope.requires_confirmation is True

    def test_all_custom(self):
        scope = SkillScope(
            modes={"dum"},
            user_enabled=False,
            requires_confirmation=True,
        )
        assert scope.modes == {"dum"}
        assert scope.user_enabled is False
        assert scope.requires_confirmation is True
