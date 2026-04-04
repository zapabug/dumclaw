"""Tests for Dumclaw LLM provider module."""

from unittest.mock import MagicMock


class TestModelTierDetection:
    """Tests for model tier detection."""

    def test_local_model_tier(self):
        from dumclaw.llm.router import ModelTier, get_model_tier

        tier = get_model_tier("granite4:1b")
        assert tier == ModelTier.LOCAL

    def test_cloud_model_tier(self):
        from dumclaw.llm.router import ModelTier, get_model_tier

        tier = get_model_tier("llama3:cloud")
        assert tier == ModelTier.CLOUD

    def test_openai_premium_tier(self):
        from dumclaw.llm.router import ModelTier, get_model_tier

        tier = get_model_tier("gpt-4o-mini")
        assert tier == ModelTier.PREMIUM

    def test_anthropic_premium_tier(self):
        from dumclaw.llm.router import ModelTier, get_model_tier

        tier = get_model_tier("claude-3-haiku")
        assert tier == ModelTier.PREMIUM


class TestProviderRouter:
    """Tests for provider routing."""

    def test_default_discovery_model(self):
        from dumclaw.llm.router import ProviderRouter

        mock_client = MagicMock()
        router = ProviderRouter(primary_client=mock_client)
        _, model = router.get_discovery_client()
        assert model == "granite4:1b"

    def test_custom_discovery_model(self):
        from dumclaw.llm.router import ProviderRouter

        mock_client = MagicMock()
        router = ProviderRouter(
            primary_client=mock_client,
            discovery_model="granite4:7b",
        )
        _, model = router.get_discovery_client()
        assert model == "granite4:7b"

    def test_custom_response_model(self):
        from dumclaw.llm.router import ProviderRouter

        mock_client = MagicMock()
        router = ProviderRouter(
            primary_client=mock_client,
            response_model="llama3:8b",
        )
        _, model = router.get_response_client()
        assert model == "llama3:8b"


class TestOllamaClient:
    """Tests for OllamaClient."""

    def test_client_init_default_url(self):
        from dumclaw.llm.ollama import OllamaClient

        client = OllamaClient()
        assert client.ollama_url == "http://localhost:11434"

    def test_client_init_custom_url(self):
        from dumclaw.llm.ollama import OllamaClient

        client = OllamaClient(ollama_url="http://custom:9999")
        assert client.ollama_url == "http://custom:9999"

    def test_is_healthy_returns_false_on_error(self):
        from dumclaw.llm.ollama import OllamaClient

        client = OllamaClient(ollama_url="http://invalid:9999")
        result = client.is_healthy()
        assert result is False


class TestCustomLLMClient:
    """Tests for CustomLLMClient."""

    def test_custom_client_init(self):
        from dumclaw.llm.custom import CustomLLMClient

        client = CustomLLMClient(
            endpoint="https://api.test.com",
            api_key="sk-test",
        )
        assert client.endpoint == "https://api.test.com"
        assert client.api_key == "sk-test"

    def test_custom_client_is_healthy_returns_false(self):
        from dumclaw.llm.custom import CustomLLMClient

        client = CustomLLMClient(
            endpoint="http://invalid:9999",
            api_key="sk-test",
        )
        result = client.is_healthy()
        assert result is False
