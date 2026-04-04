"""brain/ - DUM Intent Routing System

DUM = "Smart Router" for Dumclaw
- Sub-millisecond heuristic classification
- No LLM calls for routing decision
- JSON-only structured output
- 3-5 tools max per call
"""

from .classifier import (
    ComplexityLevel,
    IntentMode,
    IntentType,
    assess_complexity,
    classify_intent,
    classify_mode,
    requires_tools,
)
from .intent_router import DUMRouter, RouterOutput
from .tool_selector import ToolSelector, select_tools_for_intent

__all__ = [
    "classify_mode",
    "classify_intent",
    "assess_complexity",
    "requires_tools",
    "IntentMode",
    "IntentType",
    "ComplexityLevel",
    "DUMRouter",
    "RouterOutput",
    "ToolSelector",
    "select_tools_for_intent",
]
