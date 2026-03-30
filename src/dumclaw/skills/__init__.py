"""
Dumclaw Skills Module

Skills are LLM-accessible functions that can perform actions
like sending DMs, searching memories, etc.
"""

from typing import Any

from .base import BaseSkill, SkillResult
from .dm import DMSkill, get_dm_skill
from .set_admin import SetAdminSkill, get_set_admin_skill

SKILLS_REGISTRY: dict[str, BaseSkill] = {}


def register_skill(skill: BaseSkill):
    """Register a skill in the global registry."""
    SKILLS_REGISTRY[skill.name] = skill


def get_skill(name: str) -> BaseSkill | None:
    """Get a skill by name."""
    return SKILLS_REGISTRY.get(name)


def get_all_skills() -> list[BaseSkill]:
    """Get all registered skills."""
    return list(SKILLS_REGISTRY.values())


def get_tools_definition() -> list[dict[str, Any]]:
    """Get tool definitions for all skills (OpenAI format)."""
    return [skill.to_tool_definition() for skill in SKILLS_REGISTRY.values()]


async def execute_skill(name: str, **kwargs) -> SkillResult:
    """Execute a skill by name."""
    skill = get_skill(name)
    if not skill:
        return SkillResult(
            success=False,
            message=f"Skill '{name}' not found",
            error="skill_not_found",
        )
    return await skill.execute(**kwargs)


def initialize_skills():
    """Initialize all built-in skills."""
    register_skill(get_dm_skill())
    register_skill(get_set_admin_skill())


__all__ = [
    "BaseSkill",
    "SkillResult",
    "DMSkill",
    "get_dm_skill",
    "SetAdminSkill",
    "get_set_admin_skill",
    "register_skill",
    "get_skill",
    "get_all_skills",
    "get_tools_definition",
    "execute_skill",
    "initialize_skills",
]
