"""
Dumclaw Skills Module

Skills are LLM-accessible functions that can perform actions
like sending DMs, searching memories, etc.
"""

import asyncio
from typing import Any, cast

from .admin import (
    AddAllowedNpubSkill,
    ListAllowedNpubsSkill,
    RemoveAllowedNpubSkill,
    get_add_allowed_npub_skill,
    get_list_allowed_npub_skill,
    get_remove_allowed_npub_skill,
)
from .base import BaseSkill, SkillResult, SkillScope
from .cron import (
    get_cron_add_skill,
    get_cron_delete_skill,
    get_cron_disable_skill,
    get_cron_enable_skill,
    get_cron_list_skill,
)
from .cron_scheduler import CronScheduler, get_scheduler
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
from .system import get_system_status_skill
from .tasks import (
    get_tasks_add_skill,
    get_tasks_delete_skill,
    get_tasks_done_skill,
    get_tasks_list_skill,
)

SKILLS_REGISTRY: dict[str, BaseSkill] = {}

_TOOL_FUNCTIONS: dict[str, Any] = {}


def register_skill(skill: BaseSkill) -> None:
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


def get_skills_for_runtime() -> list[BaseSkill]:
    """Get skills available for current runtime mode (CLI/Nostr)."""
    from ..config import is_cli_mode

    cli_mode = is_cli_mode()
    return [
        skill
        for skill in SKILLS_REGISTRY.values()
        if skill.scope.user_enabled and (not cli_mode or skill.scope.cli_enabled)
    ]


def get_skills_by_category(category: str) -> list[BaseSkill]:
    """Get skills by category."""
    return [skill for skill in SKILLS_REGISTRY.values() if skill.scope.category == category]


def get_tools_definition() -> list[dict[str, Any]]:
    """Get tool definitions for all skills (OpenAI format)."""
    return [skill.to_tool_definition() for skill in SKILLS_REGISTRY.values()]


async def execute_skill(name: str, max_retries: int = 2, **kwargs: Any) -> SkillResult:
    """Execute a skill by name with retry support.

    Args:
        name: Skill name to execute
        max_retries: Number of retries on failure (default: 2)
        **kwargs: Arguments to pass to skill

    Returns:
        SkillResult from successful execution or after all retries exhausted
    """
    from ..security.permissions import PermissionLevel, check_skill_permission

    permission = check_skill_permission(name)

    if permission.level == PermissionLevel.BLOCKED:
        return SkillResult(
            success=False,
            message=f"Skill '{name}' is blocked. {permission.reason}",
            error="skill_blocked",
        )

    if permission.level == PermissionLevel.CONFIRM and not permission.allowed:
        return SkillResult(
            success=False,
            message=f"Skill '{name}' requires confirmation. {permission.reason}",
            error="skill_needs_confirmation",
        )

    skill = get_skill(name)
    if not skill:
        return SkillResult(
            success=False,
            message=f"Skill '{name}' not found",
            error="skill_not_found",
        )

    last_result = None
    for attempt in range(max_retries + 1):
        try:
            result = await skill.execute(**kwargs)
            if result.success:
                return result
            last_result = result
            if attempt < max_retries:
                continue
        except Exception as e:
            last_result = SkillResult(
                success=False,
                message=f"Skill execution failed: {str(e)}",
                error="execution_error",
            )
            if attempt < max_retries:
                continue

    return last_result or SkillResult(
        success=False,
        message="Skill execution failed after retries",
        error="max_retries_exceeded",
    )


def _create_tool_function(skill: BaseSkill) -> Any:
    """Create a Python function wrapper for a skill with proper signatures."""
    import inspect

    skill_name = skill.name
    params = skill.get_parameters()

    def tool_function(**kwargs: Any) -> Any:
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

    cast(Any, tool_function).__signature__ = inspect.Signature(sig_params)

    return tool_function


def get_tools_functions() -> list[Any]:
    """Get Python functions for Ollama tool calling (2024-2026 approach).

    Pass these directly to Ollama's chat() tools parameter instead of dicts.
    Filters skills based on runtime mode (CLI vs Nostr).
    """
    global _TOOL_FUNCTIONS

    if _TOOL_FUNCTIONS:
        return list(_TOOL_FUNCTIONS.values())

    functions = []
    for skill in get_skills_for_runtime():
        func = _create_tool_function(skill)
        _TOOL_FUNCTIONS[skill.name] = func
        functions.append(func)

    return functions


def initialize_skills() -> None:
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
    register_skill(get_system_status_skill())
    register_skill(get_tasks_list_skill())
    register_skill(get_tasks_add_skill())
    register_skill(get_tasks_done_skill())
    register_skill(get_tasks_delete_skill())
    register_skill(get_cron_list_skill())
    register_skill(get_cron_add_skill())
    register_skill(get_cron_enable_skill())
    register_skill(get_cron_disable_skill())
    register_skill(get_cron_delete_skill())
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
    "get_system_status_skill",
    "get_tasks_list_skill",
    "get_tasks_add_skill",
    "get_tasks_done_skill",
    "get_tasks_delete_skill",
    "get_cron_list_skill",
    "get_cron_add_skill",
    "get_cron_enable_skill",
    "get_cron_disable_skill",
    "get_cron_delete_skill",
    "CronScheduler",
    "get_scheduler",
    "register_skill",
    "get_skill",
    "get_all_skills",
    "get_skills_for_mode",
    "get_skills_for_runtime",
    "get_skills_by_category",
    "get_tools_definition",
    "get_tools_functions",
    "execute_skill",
    "initialize_skills",
]
