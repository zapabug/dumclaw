"""
Provider Routing for Dumclaw.

Routes tool discovery to premium models, response to local models.
Based on DELTA's provider routing pattern.
"""

from enum import Enum
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .ollama import OllamaClient


class ProviderRouter:
    """Routes LLM calls to appropriate providers based on task type."""

    def __init__(
        self,
        primary_client: "OllamaClient",
        discovery_model: str | None = None,
        response_model: str | None = None,
    ):
        self.primary = primary_client
        self.discovery_model = discovery_model
        self.response_model = response_model

    def get_discovery_client(self) -> tuple["OllamaClient", str]:
        if self.discovery_model:
            return self.primary, self.discovery_model
        return self.primary, self._get_default_discovery_model()

    def get_response_client(self) -> tuple["OllamaClient", str]:
        if self.response_model:
            return self.primary, self.response_model
        return self.primary, self._get_default_response_model()

    def _get_default_discovery_model(self) -> str:
        return "granite4:1b"

    def _get_default_response_model(self) -> str:
        return "granite4:1b"

    async def discovery_chat(
        self,
        messages: list[dict[str, str]],
        tools: list[dict[str, Any]] | None = None,
    ) -> Any:
        client, model = self.get_discovery_client()
        return client.chat(model=model, messages=messages, tools=tools)

    async def response_chat(
        self,
        messages: list[dict[str, str]],
        tools: list[dict[str, Any]] | None = None,
    ) -> Any:
        client, model = self.get_response_client()
        return client.chat(model=model, messages=messages, tools=tools)


class ModelTier(Enum):
    LOCAL = "local"
    PREMIUM = "premium"
    CLOUD = "cloud"


def get_model_tier(model: str) -> ModelTier:
    if ":cloud" in model.lower():
        return ModelTier.CLOUD
    if any(premium in model.lower() for premium in ["4o", "claude", "gpt", "premium"]):
        return ModelTier.PREMIUM
    return ModelTier.LOCAL
