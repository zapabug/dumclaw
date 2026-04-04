"""brain/intent_router.py - DUM Intent Router

Outputs JSON-only structured intent for tool selection.
Multiple LLM calls for complex tasks.
3-5 tools max per call.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from typing import TYPE_CHECKING

from .classifier import (
    ComplexityLevel,
    IntentMode,
    IntentType,
    assess_complexity,
    classify_intent,
    classify_mode,
    extract_intent_keywords,
    requires_tools,
)

if TYPE_CHECKING:
    pass


@dataclass
class RouterOutput:
    intent: str
    intent_type: str
    mode: str
    complexity: str
    tool_selection: list[str] = field(default_factory=list)
    cleaned_input: str = ""
    keywords: list[str] = field(default_factory=list)
    needs_memory: bool = False
    needs_internet: bool = False
    sub_tasks: list[dict[str, str | int]] = field(default_factory=list)
    confidence: float = 0.0
    raw: str = ""

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    @classmethod
    def from_json(cls, json_str: str) -> RouterOutput:
        data = json.loads(json_str)
        return cls(**data)


def clean_input(text: str) -> str:
    """Clean user input: remove noise, normalize, compress."""
    if not text:
        return ""

    text = text.strip()

    text = re.sub(r"\s+", " ", text)

    greeting_skip = {
        "hoi",
        "hey",
        "hallo",
        "hi",
        "hello",
        "goedemorgen",
        "goedemiddag",
        "goedenavond",
        "how are you",
        "hoe gaat het",
        "hoe is het",
    }
    words = text.lower().split()
    if words and words[0] in greeting_skip and len(words) < 10:
        text = " ".join(words[1:]).strip()

    rephrases = [
        r"^kan\s+je\s+",
        r"^could\s+you\s+",
        r"^would\s+you\s+",
        r"^kun\s+je\s+",
        r"^zou\s+je\s+",
        r"^i\s+want\s+",
        r"^i\s+need\s+",
        r"^i\s+wanna\s+",
        r"^ik\s+wil\s+",
        r"^ik\s+wil\s+graag\s+",
    ]
    for pattern in rephrases:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE)

    return text.strip()


def map_intent_to_tools(intent_type: IntentType, keywords: list[str]) -> list[str]:
    """Map intent to relevant tools."""
    tool_map = {
        "memory_search": ["memory_search", "memory_stats"],
        "post_note": ["post_note"],
        "send_dm": ["send_dm", "reply_dm"],
        "task": ["tasks_list", "tasks_add", "tasks_done", "tasks_delete"],
        "system": ["system_status"],
        "admin": ["set_admin_npub", "add_allowed_npub", "remove_allowed_npub"],
        "general": [],
    }

    keyword_tool_map = {
        "memory": ["memory_search"],
        "note": ["memory_search", "post_note"],
        "herinner": ["memory_search"],
        "remember": ["memory_search"],
        "task": ["tasks_list"],
        "todo": ["tasks_list"],
        "taak": ["tasks_list"],
        "post": ["post_note"],
        "dm": ["send_dm"],
        "message": ["send_dm"],
        "stuur": ["send_dm"],
        "relay": ["system_status"],
        "status": ["system_status"],
        "systeem": ["system_status"],
        "admin": ["set_admin_npub"],
        "cron": ["cron_list", "cron_add"],
        "schedule": ["cron_list", "cron_add"],
    }

    selected = set()
    for kw in keywords:
        for pattern, tools in keyword_tool_map.items():
            if pattern in kw:
                selected.update(tools)

    if not selected:
        return list(tool_map["general"])

    return list(selected)[:5]


def route_intent(text: str, available_tools: list[str] | None = None) -> RouterOutput:
    """Route user input to appropriate mode and tools.

    Sub-millisecond heuristic - no LLM calls.
    """
    raw = text

    cleaned = clean_input(text)
    keywords = extract_intent_keywords(cleaned)

    mode = classify_mode(text)
    intent_type = classify_intent(text)
    complexity = assess_complexity(text)

    needs_tools = requires_tools(text)

    needs_memory = any(
        k in cleaned.lower()
        for k in [
            "memory",
            "note",
            "herinner",
            "remember",
            "remembered",
            "weer",
            "vond",
            "zoek",
            "find",
            "search",
        ]
    )

    needs_internet = False

    intent_str = _map_intent_to_string(intent_type)

    if needs_tools:
        tool_selection = map_intent_to_tools(intent_type, keywords)
        if available_tools:
            tool_selection = [t for t in tool_selection if t in available_tools]
    else:
        tool_selection = []

    sub_tasks = []
    if complexity == ComplexityLevel.COMPLEX:
        sub_tasks = _split_into_subtasks(cleaned)

    confidence = _calculate_confidence(mode, intent_type, complexity, keywords)

    return RouterOutput(
        intent=intent_str,
        intent_type=intent_type.value,
        mode=mode.value,
        complexity=complexity.value,
        tool_selection=tool_selection,
        cleaned_input=cleaned,
        keywords=keywords,
        needs_memory=needs_memory,
        needs_internet=needs_internet,
        sub_tasks=sub_tasks,
        confidence=confidence,
        raw=raw,
    )


def _map_intent_to_string(intent_type: IntentType) -> str:
    mapping = {
        IntentType.CONVERSATIONAL: "converse",
        IntentType.QUESTION: "answer",
        IntentType.ACTION: "execute",
        IntentType.CODE: "code",
        IntentType.DEEP: "analyze",
        IntentType.GENERAL: "general",
    }
    return mapping.get(intent_type, "general")


def _split_into_subtasks(text: str) -> list[dict[str, str | int]]:
    parts = re.split(r"[;,]\s*(?:en|and|ook|also)\s*", text)
    if len(parts) <= 1:
        parts = text.split(". ")
    parts = [p.strip() for p in parts if p.strip()]
    return [{"task": p, "step": i + 1} for i, p in enumerate(parts[:3])]


def _calculate_confidence(
    mode: IntentMode,
    intent_type: IntentType,
    complexity: ComplexityLevel,
    keywords: list[str],
) -> float:
    confidence = 0.5

    if mode == IntentMode.DUM:
        confidence += 0.2
    if intent_type != IntentType.GENERAL:
        confidence += 0.15
    if complexity == ComplexityLevel.SIMPLE:
        confidence += 0.1
    if len(keywords) >= 3:
        confidence += 0.1

    return min(confidence, 1.0)


class DUMRouter:
    """DUM Intent Router - processes input and outputs JSON."""

    def __init__(self, available_tools: list[str] | None = None):
        self.available_tools = available_tools or []

    def process(self, text: str) -> RouterOutput:
        return route_intent(text, self.available_tools)

    def process_json(self, text: str) -> str:
        output = self.process(text)
        return output.to_json()

    def get_tools_for_intent(self, intent: IntentType) -> list[str]:
        return map_intent_to_tools(intent, [])
