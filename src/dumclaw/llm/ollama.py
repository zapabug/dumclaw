"""
Ollama LLM Client for Dumclaw.

Uses the official ollama Python library.
https://github.com/ollama/ollama-python
"""

from __future__ import annotations

from typing import Any, cast


class OllamaClient:
    """Client for interacting with Ollama API."""

    def __init__(self, ollama_url: str = "http://localhost:11434"):
        """
        Initialize Ollama client.

        Args:
            ollama_url: URL of Ollama server (default: http://localhost:11434)
        """
        self.ollama_url = ollama_url
        self._client: Any = None
        self._ollama: Any = None

    def _get_client(self) -> Any:
        """Lazy load ollama library."""
        if self._client is None:
            import ollama

            self._ollama = ollama
            self._client = ollama.Client(host=self.ollama_url)
        return self._client

    def health_check(self) -> tuple[bool, str]:
        """
        Check if Ollama server is healthy and accessible.

        Returns:
            Tuple of (is_healthy, message)
        """
        try:
            client = self._get_client()
            client.list()
            return True, "Ollama is running and accessible"
        except ImportError:
            return False, "Ollama library not installed (pip install ollama)"
        except Exception as e:
            error_msg = str(e).lower()
            if "connection" in error_msg or "refused" in error_msg:
                return False, "Cannot connect to Ollama. Is it running? (ollama serve)"
            return False, f"Ollama error: {e}"

    def list_models(self) -> list[dict[str, Any]]:
        """
        List available LOCAL models on the Ollama server.
        Filters out :cloud models by default.

        Returns:
            List of model info dictionaries (local only).
        """
        return self.list_local_models()

    def list_local_models(self) -> list[dict[str, Any]]:
        """
        List available LOCAL models on the Ollama server.
        Filters out :cloud models and remote models.

        Returns:
            List of model info dictionaries (local only).
        """
        try:
            client = self._get_client()
            response = client.list()
            local_models: list[dict[str, Any]] = []
            for m in response.models:
                if ":cloud" in m.model:
                    continue
                if m.size and m.size < 1000:
                    continue
                local_models.append(
                    {
                        "name": m.model,
                        "size": m.size,
                        "modified_at": str(m.modified_at) if m.modified_at else None,
                        "digest": m.digest,
                    }
                )
            return local_models
        except Exception as e:
            print(f"Error listing local models: {e}")
            return []

    def list_cloud_models(self) -> list[dict[str, Any]]:
        """
        List available CLOUD models on Ollama.
        These are models like :cloud that connect to Ollama's cloud service.

        Returns:
            List of cloud model info dictionaries.
        """
        try:
            client = self._get_client()
            response = client.list()
            cloud_models: list[dict[str, Any]] = []
            for m in response.models:
                if ":cloud" in m.model or (m.size and m.size < 1000):
                    cloud_models.append(
                        {
                            "name": m.model,
                            "size": m.size,
                            "modified_at": str(m.modified_at) if m.modified_at else None,
                            "digest": m.digest,
                        }
                    )
            return cloud_models
        except Exception as e:
            print(f"Error listing cloud models: {e}")
            return []

    def chat(
        self,
        model: str,
        messages: list[dict[str, str]],
        stream: bool = False,
        tools: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """
        Send a chat message and get a response.

        Args:
            model: Model name (e.g., 'granite4:1b')
            messages: List of message dicts with 'role' and 'content'
            stream: Enable streaming responses (not yet implemented)
            tools: Optional list of tool definitions for function calling

        Returns:
            ChatResponse with 'message' containing 'content' and 'tool_calls' if applicable.
        """
        client = self._get_client()
        try:
            kwargs: dict[str, Any] = {
                "model": model,
                "messages": messages,
                "stream": stream,
            }
            if tools:
                kwargs["tools"] = tools

            response = client.chat(**kwargs)
            return cast(dict[str, Any], response)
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
        client = self._get_client()
        try:
            response = client.embed(model=model, input=input)
            if isinstance(input, list):
                return cast(list[list[float]], response.embeddings)
            else:
                return [response.embeddings[0]] if response.embeddings else []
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
            client = self._get_client()
            client.list()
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
            client = self._get_client()
            return cast(dict[str, Any], client.show(model))
        except Exception:
            return None
