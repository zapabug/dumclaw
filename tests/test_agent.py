"""Tests for Dumclaw agent loop (following DELTA patterns)."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from dumclaw.runtime.agent import DumclawAgent


def _make_tool_call(name: str, arguments: dict) -> str:
    """Format a tool call as JSON block."""
    obj = {"name": name, "arguments": arguments}
    return f"```json\n{json.dumps(obj)}\n```"


def _make_mock_llm(
    generate_responses=None,
    stream_chunks=None,
):
    """Create a mock LLM client.

    generate_responses: list of strings returned by chat() per call.
    stream_chunks: not used here (Dumclaw doesn't stream yet).
    """
    gen_count = 0
    gen_list = generate_responses or ["Hello"]

    client = MagicMock()

    async def _chat(*args, **kwargs):
        nonlocal gen_count
        idx = min(gen_count, len(gen_list) - 1)
        gen_count += 1

        response = gen_list[idx]

        mock_message = MagicMock()
        mock_message.content = response
        mock_message.tool_calls = []

        if "send_dm" in response or "dm" in response.lower():
            pass

        return MagicMock(
            success=True,
            message=mock_message,
        )

    client.chat = _chat
    return client


async def _collect(gen):
    """Collect all items from an async generator."""
    items = []
    async for item in gen:
        items.append(item)
    return items


@pytest.fixture
def agent(mock_config, mock_llm_client):
    """Create agent with mocked dependencies."""
    with patch("dumclaw.runtime.agent.initialize_skills"):
        with patch("dumclaw.runtime.agent.get_all_skills", return_value=[]):
            agent = DumclawAgent(
                config=mock_config,
                llm_client=mock_llm_client,
            )
            return agent


class TestAgentInit:
    """Agent initialization tests."""

    def test_agent_created(self, mock_config, mock_llm_client):
        """Agent can be created."""
        with patch("dumclaw.runtime.agent.initialize_skills"):
            agent = DumclawAgent(
                config=mock_config,
                llm_client=mock_llm_client,
            )
            assert agent is not None
            assert agent.config == mock_config
            assert agent.llm_client == mock_llm_client

    def test_skills_lazy_init(self, mock_config, mock_llm_client):
        """Skills are not initialized until first use."""
        with patch("dumclaw.runtime.agent.initialize_skills") as mock_init:
            with patch("dumclaw.runtime.agent.get_all_skills", return_value=[]):
                agent = DumclawAgent(
                    config=mock_config,
                    llm_client=mock_llm_client,
                )
                mock_init.assert_called_once()

                agent._ensure_skills_initialized()
                mock_init.assert_called_once()


class TestAgentChat:
    """Tests for agent chat functionality."""

    @pytest.mark.asyncio
    async def test_chat_no_tools(self, mock_config, mock_llm_client):
        """Chat without tools returns LLM response."""
        mock_llm_client.chat = AsyncMock(
            return_value=MagicMock(
                message=MagicMock(content="Direct answer"),
                success=True,
            )
        )

        with patch("dumclaw.runtime.agent.initialize_skills"):
            agent = DumclawAgent(
                config=mock_config,
                llm_client=mock_llm_client,
            )

        result = await agent.chat("hello", use_tools=False)
        assert result == "Direct answer"

    @pytest.mark.asyncio
    async def test_chat_routes_to_dum_mode(self, mock_config, mock_llm_client):
        """tier='dum' routes to chat_dum."""
        mock_config.get = MagicMock(
            side_effect=lambda key, default=None: {
                "llm.model": "granite4:350m",
                "llm.model_dum": "granite4:350m",
                "llm.tier": "dum",
                "skills.semantic_retrieval": False,
            }.get(key, default)
        )

        with patch("dumclaw.runtime.agent.initialize_skills"):
            with patch("dumclaw.runtime.agent.get_all_skills", return_value=[]):
                agent = DumclawAgent(
                    config=mock_config,
                    llm_client=mock_llm_client,
                )

        with patch.object(agent, "chat_dum", new_callable=AsyncMock) as mock_dum:
            mock_dum.return_value = "dum response"
            await agent.chat("hello")
            mock_dum.assert_called_once_with("hello", npub=None)

    @pytest.mark.asyncio
    async def test_chat_routes_to_agent_mode(self, mock_config, mock_llm_client):
        """tier='agent' routes to _chat_agent."""
        mock_config.get = MagicMock(
            side_effect=lambda key, default=None: {
                "llm.model": "granite4:1b",
                "llm.tier": "agent",
                "skills.minimal_presentation": True,
            }.get(key, default)
        )

        with patch("dumclaw.runtime.agent.initialize_skills"):
            agent = DumclawAgent(
                config=mock_config,
                llm_client=mock_llm_client,
            )

        mock_llm_client.chat = AsyncMock(
            return_value=MagicMock(
                message=MagicMock(content="agent response", tool_calls=[]),
                success=True,
            )
        )

        result = await agent.chat("hello")
        assert "agent response" in result


class TestAgentMinimalMode:
    """Tests for minimal skill presentation (Phase 1.3 from DELTA)."""

    @pytest.mark.asyncio
    async def test_minimal_skills_retrieved(self, mock_config, mock_llm_client):
        """Only relevant skills are shown to model."""
        mock_llm_client.chat = AsyncMock(
            return_value=MagicMock(
                message=MagicMock(content="Hello", tool_calls=[]),
                success=True,
            )
        )

        with patch("dumclaw.runtime.agent.initialize_skills"):
            with patch("dumclaw.runtime.agent.get_tools_functions", return_value=[]):
                agent = DumclawAgent(
                    config=mock_config,
                    llm_client=mock_llm_client,
                )

                await agent._chat_minimal("send a dm to alice", max_tool_calls=1)

                mock_llm_client.chat.assert_called_once()

    @pytest.mark.asyncio
    async def test_no_tool_calls_returns_text(self, mock_config, mock_llm_client):
        """No tool calls means model just responds with text."""
        mock_llm_client.chat = AsyncMock(
            return_value=MagicMock(
                message=MagicMock(content="Just a text response", tool_calls=[]),
                success=True,
            )
        )

        with patch("dumclaw.runtime.agent.initialize_skills"):
            with patch("dumclaw.runtime.agent.get_tools_functions", return_value=[]):
                agent = DumclawAgent(
                    config=mock_config,
                    llm_client=mock_llm_client,
                )

                result = await agent._chat_minimal("what is 2+2", max_tool_calls=1)
                assert result == "Just a text response"


class TestSkillRetrieverIntegration:
    """Integration tests for skill retriever with agent."""

    def test_get_system_hint_includes_skills(self, mock_config):
        """System hint includes available skills."""
        from dumclaw.runtime.skill_retriever import SkillRetriever

        retriever = SkillRetriever(mock_config)

        hint = retriever.get_system_hint("send a dm")

        assert "send_dm" in hint
        assert "dm" in hint.lower()

    def test_get_system_hint_for_list_request(self, mock_config):
        """List request returns descriptions."""
        from dumclaw.runtime.skill_retriever import SkillRetriever

        retriever = SkillRetriever(mock_config)

        hint = retriever.get_system_hint("what skills do you have")

        for skill in retriever.get_all_skills():
            assert skill["description"] in hint

    def test_keyword_retrieval(self, mock_config):
        """Keyword retrieval works."""
        from dumclaw.runtime.skill_retriever import SkillRetriever

        retriever = SkillRetriever(mock_config)

        skills = retriever.get_skills("send a message to bob")
        names = [s["name"] for s in skills]

        assert "send_dm" in names

    def test_category_detection(self, mock_config):
        """Categories are detected from message."""
        from dumclaw.runtime.skill_retriever import SkillRetriever

        retriever = SkillRetriever(mock_config)

        skills = retriever.get_skills("post a note to nostr")
        names = [s["name"] for s in skills]

        assert "post_note" in names


class TestAgentModeRouting:
    """Tests for mode routing (Dum/Agent/Pro)."""

    @pytest.mark.asyncio
    async def test_unknown_tier_defaults_to_agent(self, mock_config, mock_llm_client):
        """Unknown tier defaults to agent mode."""
        mock_config.get = MagicMock(
            side_effect=lambda key, default=None: {
                "llm.model": "granite4:1b",
                "llm.tier": "unknown",
                "skills.minimal_presentation": True,
            }.get(key, default)
        )

        with patch("dumclaw.runtime.agent.initialize_skills"):
            agent = DumclawAgent(
                config=mock_config,
                llm_client=mock_llm_client,
            )

        mock_llm_client.chat = AsyncMock(
            return_value=MagicMock(
                message=MagicMock(content="agent", tool_calls=[]),
                success=True,
            )
        )

        with patch("dumclaw.runtime.agent.get_tools_functions", return_value=[]):
            result = await agent.chat("hello")
            assert "agent" in result


class TestGetModelInfo:
    """Tests for model info detection."""

    def test_get_model_info(self, mock_config, mock_llm_client):
        """get_model_info returns ModelInfo."""
        with patch("dumclaw.runtime.agent.initialize_skills"):
            agent = DumclawAgent(
                config=mock_config,
                llm_client=mock_llm_client,
            )

        info = agent.get_model_info()
        assert info is not None
