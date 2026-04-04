"""Tests for Dumclaw Brain - Intent Routing System."""

import pytest

from dumclaw.brain.classifier import (
    classify_mode,
    classify_intent,
    assess_complexity,
    requires_tools,
    is_conversational,
    extract_intent_keywords,
    IntentMode,
    IntentType,
    ComplexityLevel,
)
from dumclaw.brain.intent_router import (
    DUMRouter,
    RouterOutput,
    clean_input,
    route_intent,
)
from dumclaw.brain.tool_selector import (
    select_tools_for_intent,
    ToolSelector,
    MAX_TOOLS_PER_CALL,
)


class TestIsConversational:
    def test_greetings(self):
        assert is_conversational("hoi")
        assert is_conversational("hey")
        assert is_conversational("hallo")
        assert is_conversational("hello")
        assert is_conversational("hi")
        assert is_conversational("goedemorgen")

    def test_acknowledgments(self):
        assert is_conversational("ja")
        assert is_conversational("nee")
        assert is_conversational("yes")
        assert is_conversational("no")
        assert is_conversational("ok")
        assert is_conversational("bedankt")

    def test_non_conversational(self):
        assert not is_conversational("zoek naar mijn portland notities")
        assert not is_conversational("wat is python")
        assert not is_conversational("send dm naar npub1...")


class TestClassifyMode:
    def test_conversational_is_dum(self):
        assert classify_mode("hoi") == IntentMode.DUM
        assert classify_mode("bedankt") == IntentMode.DUM
        assert classify_mode("ja, graag") == IntentMode.DUM

    def test_simple_question_is_dum(self):
        assert classify_mode("hoi") == IntentMode.DUM

    def test_memory_search_is_agent(self):
        assert classify_mode("zoek mijn notities over portland") == IntentMode.AGENT
        assert classify_mode("find my memories about portland") == IntentMode.AGENT

    def test_task_operations_is_agent(self):
        assert classify_mode("voeg taak toe: koffie kopen") == IntentMode.AGENT
        assert classify_mode("list my tasks please") == IntentMode.AGENT

    def test_nostr_operations_is_agent(self):
        assert classify_mode("send dm naar hans") == IntentMode.AGENT
        assert classify_mode("post een note") == IntentMode.AGENT

    def test_deep_analysis_is_pro(self):
        assert classify_mode("analyseer mijn werk patronen") == IntentMode.PRO
        assert classify_mode("vergelijk de voor- en nadelen") == IntentMode.PRO


class TestClassifyIntent:
    def test_conversational(self):
        assert classify_intent("hoi") == IntentType.CONVERSATIONAL
        assert classify_intent("bedankt voor de hulp") == IntentType.CONVERSATIONAL

    def test_question(self):
        assert classify_intent("wie is de president?") == IntentType.QUESTION
        assert classify_intent("waar is amsterdam?") == IntentType.QUESTION

    def test_action(self):
        assert classify_intent("zoek mijn notities") == IntentType.ACTION
        assert classify_intent("send dm naar npub1") == IntentType.ACTION

    def test_code(self):
        assert classify_intent("fix de bug in main.py") == IntentType.CODE
        assert classify_intent("schrijf een python functie") == IntentType.CODE


class TestAssessComplexity:
    def test_simple_greeting(self):
        assert assess_complexity("hoi") == ComplexityLevel.SIMPLE

    def test_simple_short(self):
        assert assess_complexity("wat is python") == ComplexityLevel.SIMPLE

    def test_medium(self):
        text = "dit is een vraag over hoe het werkt met de verschillende onderdelen en ik wil graag een analyse van de voor- en nadelen"
        assert assess_complexity(text) == ComplexityLevel.MEDIUM

    def test_complex(self):
        text = "analyseer: vergelijk de architectuur van verschillende python frameworks. "
        text += "Geef voor- en nadelen. Maak een uitgebreide vergelijking."
        assert assess_complexity(text) == ComplexityLevel.COMPLEX


class TestRequiresTools:
    def test_memory_tools(self):
        assert requires_tools("zoek mijn memories")
        assert requires_tools("find my notes")
        assert requires_tools("vind de notitie")

    def test_nostr_tools(self):
        assert requires_tools("send dm naar npub1")
        assert requires_tools("post een note")
        assert requires_tools("stuur bericht")

    def test_task_tools(self):
        assert requires_tools("voeg taak toe")
        assert requires_tools("list tasks")
        assert requires_tools("markeer taak als done")

    def test_no_tools(self):
        assert not requires_tools("hoi hoe gaat het")
        assert not requires_tools("wat is python")


class TestExtractIntentKeywords:
    def test_basic(self):
        keywords = extract_intent_keywords("zoek mijn portland notities")
        assert "zoek" in keywords
        assert "portland" in keywords
        assert "notities" in keywords

    def test_stops_words_filtered(self):
        keywords = extract_intent_keywords("wat is python")
        assert "wat" not in keywords
        assert "is" not in keywords
        assert "python" in keywords


class TestCleanInput:
    def test_greeting_removal(self):
        cleaned = clean_input("hoi hoe gaat het met zoeken")
        assert "hoi" not in cleaned.lower() or "zoek" in cleaned.lower()

    def test_normalize_whitespace(self):
        cleaned = clean_input("zoek   mijn    notities")
        assert "  " not in cleaned

    def test_preserves_intent(self):
        cleaned = clean_input("kan je zoeken naar memories")
        assert "zoek" in cleaned.lower() or "memory" in cleaned.lower()


class TestRouterOutput:
    def test_to_json(self):
        output = RouterOutput(
            intent="search",
            intent_type="action",
            mode="agent",
            complexity="simple",
            tool_selection=["memory_search"],
            cleaned_input="zoek memories",
            keywords=["zoek", "memories"],
        )
        json_str = output.to_json()
        assert "memory_search" in json_str
        assert "zoek memories" in json_str

    def test_from_json(self):
        json_str = '{"intent": "search", "intent_type": "action", "mode": "agent", '
        json_str += '"complexity": "simple", "tool_selection": ["memory_search"], '
        json_str += '"cleaned_input": "zoek memories", "keywords": ["zoek"]}'
        output = RouterOutput.from_json(json_str)
        assert output.intent == "search"
        assert output.tool_selection == ["memory_search"]


class TestDUMRouter:
    def test_process_simple_greeting(self):
        router = DUMRouter()
        output = router.process("hoi")
        assert output.mode == "dum"
        assert output.intent_type == "conversational"

    def test_process_memory_search(self):
        router = DUMRouter(available_tools=["memory_search", "memory_stats", "system_status"])
        output = router.process("zoek memories over portland")
        assert output.mode == "agent"
        assert output.needs_memory is True
        assert len(output.keywords) > 0

    def test_process_json_output(self):
        router = DUMRouter()
        json_str = router.process_json("zoek memories")
        assert "intent" in json_str
        assert "mode" in json_str
        assert "tool_selection" in json_str


class TestRouteIntent:
    def test_memory_intent(self):
        output = route_intent("zoek mijn memories over portland")
        assert output.needs_memory is True
        assert output.intent_type == "action"

    def test_conversational_intent(self):
        output = route_intent("hoi hoe gaat het")
        assert output.mode == "dum"
        assert output.confidence > 0.5

    def test_complex_multi_part(self):
        output = route_intent("analyseer mijn werk patronen en vergelijk met vorige maand")
        assert output.complexity in ["medium", "complex"]


class TestToolSelector:
    def test_select_memory_tools(self):
        tools = select_tools_for_intent(
            keywords=["zoek", "memories"],
            intent="action",
            available_tools=["memory_search", "memory_stats", "system_status", "send_dm"],
        )
        assert "memory_search" in tools
        assert len(tools) <= MAX_TOOLS_PER_CALL

    def test_select_nostr_tools(self):
        tools = select_tools_for_intent(
            keywords=["dm", "stuur"],
            intent="action",
            available_tools=["send_dm", "reply_dm", "post_note", "memory_search"],
        )
        assert "send_dm" in tools

    def test_max_5_tools(self):
        tools = select_tools_for_intent(
            keywords=["zoek", "stuur", "post", "memory", "note", "task"],
            intent="action",
            available_tools=[
                "memory_search",
                "memory_stats",
                "send_dm",
                "post_note",
                "tasks_list",
                "tasks_add",
                "system_status",
            ],
        )
        assert len(tools) <= MAX_TOOLS_PER_CALL

    def test_fallback_to_first_available(self):
        tools = select_tools_for_intent(
            keywords=["onbekend"],
            intent="general",
            available_tools=["memory_search", "system_status"],
        )
        assert len(tools) >= 1

    def test_tool_selector_class(self):
        selector = ToolSelector(["memory_search", "send_dm", "post_note"])
        tools = selector.select(["memory", "zoek"], "action")
        assert "memory_search" in tools


class TestToolSelectorIntegration:
    def test_with_available_tools_filter(self):
        available = ["memory_search", "system_status"]
        tools = select_tools_for_intent(
            keywords=["memory", "dm"],
            intent="action",
            available_tools=available,
        )
        assert "send_dm" not in tools
        assert "memory_search" in tools
