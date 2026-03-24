"""
Dumclaw v2 - LLM Layer
Ollama integration for inference and embeddings
"""

from .ollama import (
    OllamaClient,
    GenerationRequest,
    GenerationResponse,
    EmbeddingRequest,
    EmbeddingResponse,
    get_client,
)

__all__ = [
    "OllamaClient",
    "GenerationRequest",
    "GenerationResponse", 
    "EmbeddingRequest",
    "EmbeddingResponse",
    "get_client",
]
