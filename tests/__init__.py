"""Dumclaw tests package."""

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.fixture
def mock_config():
    """Mock config for testing."""
    config = MagicMock()
    config.get = MagicMock(
        side_effect=lambda key, default=None: {
            "llm.model": "granite4:1b",
            "llm.model_dum": "granite4:350m",
            "llm.tier": "agent",
            "skills.minimal_presentation": True,
            "skills.semantic_retrieval": False,
            "skills.max_skills_shown": 3,
            "agent.name": "Gerald",
            "agent.persona": "grumpy",
        }.get(key, default)
    )
    return config


@pytest.fixture
def mock_llm_client():
    """Mock LLM client for testing."""
    client = MagicMock()
    client.chat = AsyncMock(return_value=MagicMock(message=MagicMock(content="Test response")))
    return client


@pytest.fixture
def mock_memory_store():
    """Mock memory store for testing."""
    return None


@pytest.fixture
def mock_skill_result():
    """Mock skill result."""
    from dumclaw.skills.base import SkillResult

    return SkillResult(
        success=True,
        message="Skill executed successfully",
        data=None,
    )
