"""
Dumclaw Skills Module

Skills are LLM-accessible functions that can perform actions
like sending DMs, searching memories, etc.
"""

import asyncio
from typing import Any

from .admin import (
    AddAllowedNpubSkill,
    ListAllowedNpubsSkill,
    RemoveAllowedNpubSkill,
    get_add_allowed_npub_skill,
    get_list_allowed_npub_skill,
    get_remove_allowed_npub_skill,
)
from .base import BaseSkill, SkillResult, SkillScope
from .dm import DMSkill, get_dm_skill
from .memory import (
    MemorySearchSkill,
    MemoryStoreSkill,
    get_memory_search_skill,
    get_memory_store_skill,
)
from .nostr import (
    PostNoteSkill,
    ReplyToDMSkill,
    get_post_note_skill,
    get_reply_dm_skill,
)
from .set_admin import SetAdminSkill, get_set_admin_skill

SKILLS_REGISTRY: dict[str, BaseSkill] = {}

_TOOL_FUNCTIONS: dict[str, Any] = {}


def register_skill(skill: BaseSkill):
    """Register a skill in the global registry."""
    SKILLS_REGISTRY[skill.name] = skill


def get_skill(name: str) -> BaseSkill | None:
    """Get a skill by name."""
    return SKILLS_REGISTRY.get(name)


def get_all_skills() -> list[BaseSkill]:
    """Get all registered skills."""
    return list(SKILLS_REGISTRY.values())


def get_skills_for_mode(mode: str) -> list[BaseSkill]:
    """Get skills available for a specific mode."""
    return [
        skill
        for skill in SKILLS_REGISTRY.values()
        if mode in skill.scope.modes and skill.scope.user_enabled
    ]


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


def _create_tool_function(skill: BaseSkill):
    """Create a Python function wrapper for a skill with proper signatures."""
    import inspect

    skill_name = skill.name
    params = skill.get_parameters()

    def tool_function(**kwargs):
        """Tool function wrapper for async skill."""
        return asyncio.run(execute_skill(skill_name, **kwargs))

    tool_function.__name__ = skill_name
    tool_function.__doc__ = skill.description

    sig_params = []
    for param_name, param_info in params.items():
        annotation = param_info.get("type", "str")
        if annotation == "integer":
            annotation = int
        elif annotation in ("number", "float"):
            annotation = float
        elif annotation == "boolean":
            annotation = bool
        else:
            annotation = str
        sig_params.append(
            inspect.Parameter(param_name, inspect.Parameter.KEYWORD_ONLY, annotation=annotation)
        )

    tool_function.__signature__ = inspect.Signature(sig_params)

    return tool_function


def get_tools_functions() -> list[Any]:
    """Get Python functions for Ollama tool calling (2024-2026 approach).

    Pass these directly to Ollama's chat() tools parameter instead of dicts.
    """
    global _TOOL_FUNCTIONS

    if _TOOL_FUNCTIONS:
        return list(_TOOL_FUNCTIONS.values())

    functions = []
    for skill in SKILLS_REGISTRY.values():
        func = _create_tool_function(skill)
        _TOOL_FUNCTIONS[skill.name] = func
        functions.append(func)

    return functions


def initialize_skills():
    """Initialize all built-in skills."""
    register_skill(get_dm_skill())
    register_skill(get_set_admin_skill())
    register_skill(get_memory_search_skill())
    register_skill(get_memory_store_skill())
    register_skill(get_reply_dm_skill())
    register_skill(get_post_note_skill())
    register_skill(get_add_allowed_npub_skill())
    register_skill(get_remove_allowed_npub_skill())
    register_skill(get_list_allowed_npub_skill())
    get_tools_functions()


__all__ = [
    "BaseSkill",
    "SkillResult",
    "SkillScope",
    "DMSkill",
    "get_dm_skill",
    "SetAdminSkill",
    "get_set_admin_skill",
    "MemorySearchSkill",
    "MemoryStoreSkill",
    "get_memory_search_skill",
    "get_memory_store_skill",
    "ReplyToDMSkill",
    "PostNoteSkill",
    "get_reply_dm_skill",
    "get_post_note_skill",
    "AddAllowedNpubSkill",
    "RemoveAllowedNpubSkill",
    "ListAllowedNpubsSkill",
    "get_add_allowed_npub_skill",
    "get_remove_allowed_npub_skill",
    "get_list_allowed_npub_skill",
    "register_skill",
    "get_skill",
    "get_all_skills",
    "get_skills_for_mode",
    "get_tools_definition",
    "get_tools_functions",
    "execute_skill",
    "initialize_skills",
]
