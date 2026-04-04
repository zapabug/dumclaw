from typing import cast

from ..llm.ollama import OllamaClient

_embedder_instance: OllamaClient | None = None


def get_embedder(ollama_url: str = "http://localhost:11434") -> OllamaClient:
    global _embedder_instance
    if _embedder_instance is None:
        _embedder_instance = OllamaClient(ollama_url=ollama_url)
    return _embedder_instance


def embed(text: str, model: str = "nomic-embed-text") -> list[float]:
    embedder = get_embedder()
    return cast(list[float], embedder.embed(model, text))


async def embed_batch(texts: list[str], model: str = "nomic-embed-text") -> list[list[float]]:
    embedder = get_embedder()
    return [cast(list[float], embedder.embed(t, model)) for t in texts]
