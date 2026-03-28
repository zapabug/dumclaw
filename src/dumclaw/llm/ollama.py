"""
Ollama LLM Client for Dumclaw.

Uses the official ollama Python library.
https://github.com/ollama/ollama-python
"""

from typing import Any

import ollama


class OllamaClient:
    """Client for interacting with Ollama API."""

    def __init__(self, ollama_url: str = "http://localhost:11434"):
        """
        Initialize Ollama client.

        Args:
            ollama_url: URL of Ollama server (default: http://localhost:11434)
        """
        self.ollama_url = ollama_url
        self._client = ollama.Client(host=ollama_url)

    def list_models(self) -> list[dict[str, Any]]:
        """
        List available models on the Ollama server.

        Returns:
            List of model info dictionaries.
        """
        try:
            response = self._client.list()
            return response.get("models", [])
        except Exception as e:
            print(f"Error listing models: {e}")
            return []

    def chat(
        self,
        model: str,
        messages: list[dict[str, str]],
        stream: bool = False,
    ) -> dict[str, Any]:
        """
        Send a chat message and get a response.

        Args:
            model: Model name (e.g., 'granite4:1b')
            messages: List of message dicts with 'role' and 'content'
            stream: Enable streaming responses (not yet implemented)

        Returns:
            Response dict with 'message' containing 'content'.
        """
        try:
            response = self._client.chat(
                model=model,
                messages=messages,
                stream=stream,
            )
            return response
        except ollama.ResponseError as e:
            print(f"Ollama error: {e.error}")
            raise
        except Exception as e:
            print(f"Error calling Ollama: {e}")
            raise

    def embed(self, model: str, input: str | list[str]) -> list[float] | list[list[float]]:
        """
        Generate embeddings for text.

        Args:
            model: Embedding model name (e.g., 'nomic-embed-text')
            input: Text or list of texts to embed

        Returns:
            Embedding vector(s) as list of floats.
        """
        try:
            response = self._client.embed(model=model, input=input)
            return response.get("embeddings", [])
        except Exception as e:
            print(f"Error generating embeddings: {e}")
            raise

    def is_healthy(self) -> bool:
        """
        Check if Ollama server is reachable.

        Returns:
            True if server responds, False otherwise.
        """
        try:
            self._client.list()
            return True
        except Exception:
            return False

    def get_model_info(self, model: str) -> dict[str, Any] | None:
        """
        Get information about a specific model.

        Args:
            model: Model name

        Returns:
            Model info dict or None if not found.
        """
        try:
            return self._client.show(model)
        except Exception:
            return None
