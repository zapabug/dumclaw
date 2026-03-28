from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..config import Config
    from ..llm.ollama import OllamaClient
    from ..memory.encrypted_store import EncryptedMemoryStore
    from .tier import ModelInfo


class DumclawAgent:
    def __init__(
        self,
        config: "Config",
        llm_client: "OllamaClient",
        memory_store: "EncryptedMemoryStore | None" = None,
    ):
        self.config = config
        self.llm_client = llm_client
        self.memory_store = memory_store

    async def chat(self, message: str) -> str:
        response = await self.llm_client.chat([
            {"role": "user", "content": message}
        ])
        return response

    def get_model_info(self) -> "ModelInfo":
        from .tier import ModelDetector
        detector = ModelDetector()
        return detector.detect(self.config.model)
