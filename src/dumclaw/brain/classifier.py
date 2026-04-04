"""brain/classifier.py - Intent Classification

Sub-millisecond heuristic classification. No LLM calls.
Based on DELTA's classifier patterns.
"""

from __future__ import annotations

import re
from enum import Enum


class IntentMode(Enum):
    DUM = "dum"
    AGENT = "agent"
    PRO = "pro"


class IntentType(Enum):
    CONVERSATIONAL = "conversational"
    QUESTION = "question"
    ACTION = "action"
    CODE = "code"
    DEEP = "deep"
    GENERAL = "general"


class ComplexityLevel(Enum):
    SIMPLE = "simple"
    MEDIUM = "medium"
    COMPLEX = "complex"


# Patterns for classification
_CONVERSATIONAL_PATTERNS = [
    r"^(hoi|hey|hallo|hi|hello|goedemorgen|goedemiddag|goedenavond)\b",
    r"^(bedankt|dankje|thanks|thank you)\b",
    r"^(ja|nee|yes|no|ok|oké)\b",
    r"^(wat|hoe)\s+gaat\s+(het|je)\b",
    r"^(how\s+are|how('s| is) it)\b",
]

_COMPLEXITY_KEYWORDS = [
    "analyseer",
    "analyze",
    "vergelijk",
    "compare",
    "evalueer",
    "evaluate",
    "strategie",
    "strategy",
    "architectuur",
    "architecture",
    "voor- en nadelen",
    "pros and cons",
    "trade-off",
    "afweging",
    "ontwerp",
    "design",
    "refactor",
    "debug",
]

_TOOL_PATTERNS = [
    "lees",
    "read",
    "schrijf",
    "write",
    "maak",
    "create",
    "delete",
    "verwijder",
    "zoek",
    "search",
    "find",
    "send",
    "stuur",
    "post",
    "publish",
    "plan",
    "schedule",
    "afspraak",
    "appointment",
    "bereken",
    "calculate",
    "compute",
    "system",
    "status",
    "installeer",
    "install",
    "memory",
    "memories",
    "herinnering",
    "note",
    "notities",
]

_CODE_PATTERNS = [
    "code",
    "functie",
    "function",
    "bug",
    "error",
    "exception",
    "script",
    "program",
    "debug",
    "refactor",
    "implement",
    "syntax",
    "compile",
    "runtime",
    "traceback",
    "python",
    "javascript",
    "rust",
    "java",
    "typescript",
    "```",
    "def ",
    "class ",
    "import ",
]

_DEEP_PATTERNS = [
    "analyseer",
    "analyze",
    "vergelijk",
    "compare",
    "evalueer",
    "evaluate",
    "strategie",
    "strategy",
    "architectuur",
    "voor- en nadelen",
    "pros and cons",
    "trade-off",
]

_QUESTION_MARKERS = [
    "wat",
    "what",
    "hoe",
    "how",
    "waarom",
    "why",
    "wanneer",
    "when",
    "wie",
    "who",
    "waar",
    "where",
    "welke",
    "which",
    "hoeveel",
    "how much",
    "how many",
    "?",
]


def _has_word(word: str, text: str) -> bool:
    return bool(re.search(r"\b" + re.escape(word) + r"\b", text))


def _matches_patterns(text: str, patterns: list[str]) -> bool:
    text_lower = text.lower()
    for pattern in patterns:
        if re.search(pattern, text_lower):
            return True
    return False


def is_conversational(text: str) -> bool:
    if not text or not text.strip():
        return True
    return _matches_patterns(text, _CONVERSATIONAL_PATTERNS)


def classify_mode(text: str) -> IntentMode:
    """Classify into DUM/AGENT/PRO mode.

    DUM: Conversational, simple questions, no tools needed
    AGENT: Needs tools, moderate complexity
    PRO: Deep reasoning, research, cloud escalation
    """
    if not text:
        return IntentMode.DUM

    text_lower = text.lower().strip()
    word_count = len(text_lower.split())

    if requires_tools(text):
        return IntentMode.AGENT

    if is_conversational(text):
        return IntentMode.DUM

    if _matches_patterns(text, _CONVERSATIONAL_PATTERNS):
        return IntentMode.DUM

    if _matches_patterns(text, _DEEP_PATTERNS):
        return IntentMode.PRO

    complexity = assess_complexity(text)
    if complexity == ComplexityLevel.COMPLEX:
        return IntentMode.PRO

    if word_count > 100:
        return IntentMode.PRO

    if word_count <= 3 and "?" not in text:
        return IntentMode.DUM

    return IntentMode.AGENT


def classify_intent(text: str) -> IntentType:
    """Classify user intent type."""
    if not text:
        return IntentType.GENERAL

    text_lower = text.lower().strip()

    if is_conversational(text):
        return IntentType.CONVERSATIONAL

    if _matches_patterns(text, _CODE_PATTERNS):
        return IntentType.CODE

    if _matches_patterns(text, _DEEP_PATTERNS):
        return IntentType.DEEP

    if any(m in text_lower for m in _QUESTION_MARKERS):
        return IntentType.QUESTION

    if any(p in text_lower for p in _TOOL_PATTERNS):
        return IntentType.ACTION

    return IntentType.GENERAL


def assess_complexity(text: str) -> ComplexityLevel:
    """Assess query complexity: simple/medium/complex."""
    if not text:
        return ComplexityLevel.SIMPLE

    text_lower = text.lower().strip()
    word_count = len(text_lower.split())

    if _matches_patterns(text, _CONVERSATIONAL_PATTERNS):
        return ComplexityLevel.SIMPLE

    if word_count <= 5 and not any(kw in text_lower for kw in _COMPLEXITY_KEYWORDS):
        return ComplexityLevel.SIMPLE

    score = 0
    if word_count > 100:
        score += 2
    elif word_count > 50:
        score += 1

    score += sum(1 for kw in _COMPLEXITY_KEYWORDS if kw in text_lower)

    if re.search(r"(\d+\.\s|\n-\s|\n\*\s)", text):
        score += 1
    if text.count("?") >= 2:
        score += 1

    if score >= 3:
        return ComplexityLevel.COMPLEX
    if score >= 1 or word_count > 20:
        return ComplexityLevel.MEDIUM
    return ComplexityLevel.SIMPLE


def requires_tools(text: str) -> bool:
    """Detect if query needs tool calling."""
    if not text:
        return False

    text_lower = text.lower().strip()

    tool_keywords = [
        "lees",
        "read",
        "schrijf",
        "write",
        "maak",
        "create",
        "verwijder",
        "delete",
        "kopieer",
        "copy",
        "zoek",
        "search",
        "find",
        "vind",
        "send",
        "stuur",
        "post",
        "publish",
        "plaats",
        "plan",
        "schedule",
        "afspraak",
        "appointment",
        "agenda",
        "bereken",
        "calculate",
        "compute",
        "installeer",
        "install",
        "update",
        "restart",
        "system",
        "status",
        "systeem",
        "memory",
        "memories",
        "herinnering",
        "note",
        "notities",
        "task",
        "taak",
        "todo",
        "relay",
        "npub",
        "dm",
        "nostr",
    ]

    if any(kw in text_lower for kw in tool_keywords):
        return True

    file_patterns = [
        r"lees\s+(de|het|mijn|~/|/|\.)",
        r"read\s+(the|my|~/|/|\.)",
        r"~\/",
        r"/etc/",
        r"/tmp/",
        r"bestand",
        r"file",
    ]

    for pattern in file_patterns:
        if re.search(pattern, text_lower):
            return True

    return False


def extract_intent_keywords(text: str) -> list[str]:
    """Extract key intent keywords from text."""
    if not text:
        return []

    stop_words = {
        "is",
        "de",
        "het",
        "een",
        "van",
        "op",
        "in",
        "naar",
        "voor",
        "the",
        "a",
        "an",
        "of",
        "or",
        "and",
        "to",
        "on",
        "ik",
        "je",
        "jij",
        "i",
        "you",
        "we",
        "us",
        "wat",
        "hoe",
        "waarom",
        "wie",
        "what",
        "how",
        "why",
        "some",
        "any",
    }

    words = text.lower().split()
    keywords = [w for w in words if w not in stop_words and len(w) > 2]
    return keywords[:10]
