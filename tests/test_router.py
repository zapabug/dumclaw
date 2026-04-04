"""Tests for Dumclaw provider routing (following DELTA patterns)."""

from unittest.mock import MagicMock

import pytest

from dumclaw.llm.router import ModelTier, ProviderRouter, get_model_tier


@pytest.fixture
def mock_client():
    return MagicMock()


class TestProviderRouter:
    """Tests for ProviderRouter."""

    def test_router_initialization(self, mock_client):
        router = ProviderRouter(primary_client=mock_client)
        assert router.primary == mock_client

    def test_discovery_client_uses_custom_model(self, mock_client):
        router = ProviderRouter(
            primary_client=mock_client,
            discovery_model="granite4:7b",
        )
        client, model = router.get_discovery_client()
        assert client == mock_client
        assert model == "granite4:7b"

    def test_response_client_uses_custom_model(self, mock_client):
        router = ProviderRouter(
            primary_client=mock_client,
            response_model="llama3:8b",
        )
        client, model = router.get_response_client()
        assert client == mock_client
        assert model == "llama3:8b"

    def test_discovery_client_defaults(self, mock_client):
        router = ProviderRouter(primary_client=mock_client)
        client, model = router.get_discovery_client()
        assert model == "granite4:1b"

    def test_response_client_defaults(self, mock_client):
        router = ProviderRouter(primary_client=mock_client)
        client, model = router.get_response_client()
        assert model == "granite4:1b"


class TestModelTier:
    """Tests for model tier detection."""

    def test_cloud_model(self):
        tier = get_model_tier("llama3.1:cloud")
        assert tier == ModelTier.CLOUD

    def test_premium_openai(self):
        tier = get_model_tier("gpt-4o")
        assert tier == ModelTier.PREMIUM

    def test_premium_anthropic(self):
        tier = get_model_tier("claude-3-sonnet")
        assert tier == ModelTier.PREMIUM

    def test_local_model(self):
        tier = get_model_tier("granite4:1b")
        assert tier == ModelTier.LOCAL

    def test_local_with_tag(self):
        tier = get_model_tier("llama3:8b-instruct")
        assert tier == ModelTier.LOCAL

    def test_case_insensitive(self):
        tier = get_model_tier("GPT-4O")
        assert tier == ModelTier.PREMIUM


class TestDiscoveryVsResponseRouting:
    """Tests for separating tool discovery from response."""

    def test_different_models(self, mock_client):
        router = ProviderRouter(
            primary_client=mock_client,
            discovery_model="granite4:7b",
            response_model="granite4:1b",
        )

        _, discovery_model = router.get_discovery_client()
        _, response_model = router.get_response_client()

        assert discovery_model != response_model
        assert discovery_model == "granite4:7b"
        assert response_model == "granite4:1b"
