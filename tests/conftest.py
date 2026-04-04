"""Shared fixtures for Dumclaw tests."""

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.fixture
def mock_config():
    """Mock configuration."""
    config = MagicMock()
    config.get = MagicMock(return_value=None)
    config.get.side_effect = lambda key, default=None: {
        "llm.model": "granite4:1b",
        "llm.model_dum": "granite4:350m",
        "llm.tier": "agent",
        "skills.minimal_presentation": True,
        "skills.semantic_retrieval": False,
        "skills.max_skills_shown": 3,
        "agent.name": "TestBot",
        "agent.persona": "professional",
        "security.admin_npub": "npub1test123",
        "security.allowed_npubs": [],
    }.get(key, default)
    return config


@pytest.fixture
def mock_llm_client():
    """Mock LLM client."""
    client = MagicMock()
    client.chat = AsyncMock(
        return_value=MagicMock(
            message=MagicMock(content="Test response"),
            success=True,
        )
    )
    return client
