"""brain/tool_selector.py - Tool Selection for DUM Intent Router

Selects 3-5 tools max based on intent.
Integrates with Dumclaw's skill system.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass

MAX_TOOLS_PER_CALL = 5


TOOL_CATEGORY_MAP = {
    "memory": ["memory_search", "memory_stats", "embed_memories"],
    "nostr": ["send_dm", "reply_dm", "post_note"],
    "task": ["tasks_list", "tasks_add", "tasks_done", "tasks_delete"],
    "cron": ["cron_list", "cron_add", "cron_enable", "cron_disable", "cron_delete"],
    "system": ["system_status"],
    "admin": ["set_admin_npub", "add_allowed_npub", "remove_allowed_npub", "list_allowed_npubs"],
}

KEYWORD_TOOLS = {
    "memory": ["memory_search", "memory_stats"],
    "remember": ["memory_search"],
    "herinner": ["memory_search"],
    "note": ["memory_search", "post_note"],
    "notities": ["memory_search"],
    "zoek": ["memory_search"],
    "search": ["memory_search"],
    "find": ["memory_search"],
    "vind": ["memory_search"],
    "task": ["tasks_list", "tasks_add"],
    "todo": ["tasks_list"],
    "taak": ["tasks_list"],
    "afgerond": ["tasks_done"],
    "done": ["tasks_done"],
    "verwijder": ["tasks_delete"],
    "delete": ["tasks_delete"],
    "post": ["post_note"],
    "plaats": ["post_note"],
    "schrijf": ["post_note"],
    "write": ["post_note"],
    "dm": ["send_dm"],
    "message": ["send_dm"],
    "stuur": ["send_dm"],
    "send": ["send_dm"],
    "relay": ["system_status"],
    "status": ["system_status"],
    "systeem": ["system_status"],
    "admin": ["set_admin_npub"],
    "npub": ["set_admin_npub"],
    "cron": ["cron_list", "cron_add"],
    "schedule": ["cron_list", "cron_add"],
    "plan": ["cron_list", "cron_add"],
}


def select_tools_for_intent(
    keywords: list[str],
    intent: str,
    available_tools: list[str],
    max_tools: int = MAX_TOOLS_PER_CALL,
) -> list[str]:
    """Select tools based on keywords and intent.

    Returns up to max_tools from available_tools.
    """
    selected: set[str] = set()

    for kw in keywords:
        kw_lower = kw.lower()
        for pattern, tools in KEYWORD_TOOLS.items():
            if pattern in kw_lower:
                selected.update(tools)

    if not selected:
        selected.update(_default_tools_for_intent(intent))

    available_set = set(available_tools)
    selected = selected.intersection(available_set)

    result = list(selected)[:max_tools]

    if not result and available_tools:
        result = [available_tools[0]]

    return result


def _default_tools_for_intent(intent: str) -> list[str]:
    defaults = {
        "answer": [],
        "converse": [],
        "execute": ["system_status"],
        "code": ["system_status"],
        "analyze": [],
        "general": ["system_status"],
    }
    return defaults.get(intent, [])


def get_tools_for_category(category: str, available_tools: list[str]) -> list[str]:
    """Get all tools in a category."""
    category_tools = TOOL_CATEGORY_MAP.get(category, [])
    return [t for t in category_tools if t in available_tools]


def filter_tools_by_keywords(
    tools: list[str],
    keywords: list[str],
    available_tools: list[str],
) -> list[str]:
    """Filter tools by keywords."""
    if not keywords:
        return tools[:MAX_TOOLS_PER_CALL]

    selected: set[str] = set()

    for kw in keywords:
        kw_lower = kw.lower()
        for pattern, tool_list in KEYWORD_TOOLS.items():
            if pattern in kw_lower:
                selected.update(tool_list)

    if not selected:
        return tools[:MAX_TOOLS_PER_CALL]

    available_set = set(available_tools)
    selected = selected.intersection(available_set)

    return list(selected)[:MAX_TOOLS_PER_CALL]


class ToolSelector:
    """Tool selector for DUM router."""

    def __init__(self, available_tools: list[str]):
        self.available_tools = available_tools

    def select(self, keywords: list[str], intent: str) -> list[str]:
        return select_tools_for_intent(keywords, intent, self.available_tools)

    def select_for_category(self, category: str) -> list[str]:
        return get_tools_for_category(category, self.available_tools)
