from typing import Any

from ..llm.ollama import OllamaClient

_embedder_instance: OllamaClient | None = None


def get_embedder(base_url: str = "http://localhost:11434") -> OllamaClient:
    global _embedder_instance
    if _embedder_instance is None:
        _embedder_instance = OllamaClient(base_url=base_url)
    return _embedder_instance


async def embed(text: str, model: str = "nomic-embed-text") -> list[float]:
    embedder = get_embedder()
    return await embedder.embed(text, model)


async def embed_batch(texts: list[str], model: str = "nomic-embed-text") -> list[list[float]]:
    embedder = get_embedder()
    return [await embedder.embed(t, model) for t in texts]
