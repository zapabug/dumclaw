"""Tests for Dumclaw system skills."""


import pytest


class TestSystemStatusSkill:
    """Tests for system_status skill."""

    def test_skill_registered(self):
        from dumclaw.skills import get_skill, initialize_skills

        initialize_skills()
        skill = get_skill("system_status")
        assert skill is not None
        assert skill.name == "system_status"

    def test_skill_category(self):
        from dumclaw.skills import get_skill, initialize_skills

        initialize_skills()
        skill = get_skill("system_status")
        assert skill.scope.category == "system"

    def test_skill_modes(self):
        from dumclaw.skills import get_skill, initialize_skills

        initialize_skills()
        skill = get_skill("system_status")
        assert "dum" in skill.scope.modes
        assert "agent" in skill.scope.modes
        assert "pro" in skill.scope.modes

    @pytest.mark.asyncio
    async def test_execute_returns_result(self):
        from dumclaw.skills import get_skill

        skill = get_skill("system_status")
        result = await skill.execute()
        assert result.success is True
        assert "Host:" in result.message
        assert "CPU:" in result.message
        assert "RAM:" in result.message


class TestGetSystemStatus:
    """Tests for system status function."""

    def test_get_status_returns_structure(self):
        from dumclaw.skills.system import SystemStatus, get_system_status

        status = get_system_status()
        assert isinstance(status, SystemStatus)
        assert status.hostname is not None
        assert status.cpu_cores > 0
