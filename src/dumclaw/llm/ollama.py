"""
Ollama LLM Client for Dumclaw.

Uses the official ollama Python library.
https://github.com/ollama/ollama-python
"""

from typing import Any, AsyncIterator, Callable, Union

from ollama import ChatResponse


class OllamaClient:
    """Client for interacting with Ollama API."""

    def __init__(self, ollama_url: str = "http://localhost:11434"):
        """
        Initialize Ollama client.

        Args:
            ollama_url: URL of Ollama server (default: http://localhost:11434)
        """
        self.ollama_url = ollama_url
        self._client = None
        self._ollama = None

    def _get_client(self):
        """Lazy load ollama library."""
        if self._client is None:
            import ollama

            self._ollama = ollama
            self._client = ollama.Client(host=self.ollama_url)
        return self._client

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
            local_models = []
            for m in response.models:
                model_name = m.model or ""
                if ":cloud" in model_name:
                    continue
                if m.size and m.size < 1000:
                    continue
                local_models.append(
                    {
                        "name": model_name,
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
            cloud_models = []
            for m in response.models:
                model_name = m.model or ""
                if ":cloud" in model_name or (m.size and m.size < 1000):
                    cloud_models.append(
                        {
                            "name": model_name,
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
        tools: list[dict[str, Any] | Callable] | None = None,
    ) -> ChatResponse:
        """
        Send a chat message and get a response.

        Args:
            model: Model name (e.g., 'granite4:1b')
            messages: List of message dicts with 'role' and 'content'
            stream: Enable streaming responses
            tools: List of tool definitions (function calling)

        Returns:
            ChatResponse with 'message' containing 'content'.
        """
        client = self._get_client()
        try:
            response = client.chat(
                model=model,
                messages=messages,
                stream=stream,
                tools=tools,
            )
            return response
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
            client = self._get_client()
            client.list()
            return True
        except Exception:
            return False

    def get_model_info(self, model: str) -> Any:
        """
        Get information about a specific model.

        Args:
            model: Model name

        Returns:
            Model info object or None if not found.
        """
        try:
            client = self._get_client()
            return client.show(model)
        except Exception:
            return None


class AsyncOllamaClient:
    """Async client for interacting with Ollama API."""

    def __init__(self, ollama_url: str = "http://localhost:11434"):
        """
        Initialize async Ollama client.

        Args:
            ollama_url: URL of Ollama server (default: http://localhost:11434)
        """
        self.ollama_url = ollama_url
        self._client = None

    async def _get_client(self):
        """Lazy load async ollama library."""
        if self._client is None:
            import ollama

            self._client = ollama.AsyncClient(host=self.ollama_url)
        return self._client

    async def list_models(self) -> list[dict[str, Any]]:
        """
        List available LOCAL models on the Ollama server.

        Returns:
            List of model info dictionaries (local only).
        """
        return await self.list_local_models()

    async def list_local_models(self) -> list[dict[str, Any]]:
        """
        List available LOCAL models on the Ollama server.

        Returns:
            List of model info dictionaries (local only).
        """
        try:
            client = await self._get_client()
            response = await client.list()
            local_models = []
            for m in response.models:
                model_name = m.model or ""
                if ":cloud" in model_name:
                    continue
                if m.size and m.size < 1000:
                    continue
                local_models.append(
                    {
                        "name": model_name,
                        "size": m.size,
                        "modified_at": str(m.modified_at) if m.modified_at else None,
                        "digest": m.digest,
                    }
                )
            return local_models
        except Exception as e:
            print(f"Error listing local models: {e}")
            return []

    async def list_cloud_models(self) -> list[dict[str, Any]]:
        """
        List available CLOUD models on Ollama.

        Returns:
            List of cloud model info dictionaries.
        """
        try:
            client = await self._get_client()
            response = await client.list()
            cloud_models = []
            for m in response.models:
                model_name = m.model or ""
                if ":cloud" in model_name or (m.size and m.size < 1000):
                    cloud_models.append(
                        {
                            "name": model_name,
                            "size": m.size,
                            "modified_at": str(m.modified_at) if m.modified_at else None,
                            "digest": m.digest,
                        }
                    )
            return cloud_models
        except Exception as e:
            print(f"Error listing cloud models: {e}")
            return []

    async def chat(
        self,
        model: str,
        messages: list[dict[str, str]],
        stream: bool = False,
        tools: list[dict[str, Any] | Callable] | None = None,
    ) -> ChatResponse:
        """
        Send a chat message and get a response.

        Args:
            model: Model name (e.g., 'granite4:1b')
            messages: List of message dicts with 'role' and 'content'
            stream: Enable streaming responses
            tools: List of tool definitions (function calling)

        Returns:
            ChatResponse with 'message' containing 'content'.
        """
        client = await self._get_client()
        try:
            response = await client.chat(
                model=model,
                messages=messages,
                stream=stream,
                tools=tools,
            )
            return response
        except Exception as e:
            print(f"Error calling Ollama: {e}")
            raise

    async def chat_stream(
        self,
        model: str,
        messages: list[dict[str, str]],
        tools: list[dict[str, Any] | Callable] | None = None,
    ) -> AsyncIterator[ChatResponse]:
        """
        Stream chat response chunks.

        Args:
            model: Model name (e.g., 'granite4:1b')
            messages: List of message dicts with 'role' and 'content'
            tools: List of tool definitions (function calling)

        Yields:
            Response chunks as ChatResponse.
        """
        client = await self._get_client()
        try:
            async for chunk in await client.chat(
                model=model,
                messages=messages,
                stream=True,
                tools=tools,
            ):
                yield chunk
        except Exception as e:
            print(f"Error streaming from Ollama: {e}")
            raise

    async def embed(
        self, model: str, input: str | list[str]
    ) -> list[float] | list[list[float]]:
        """
        Generate embeddings for text.

        Args:
            model: Embedding model name (e.g., 'nomic-embed-text')
            input: Text or list of texts to embed

        Returns:
            Embedding vector(s) as list of floats.
        """
        client = await self._get_client()
        try:
            response = await client.embed(model=model, input=input)
            return response.get("embeddings", [])
        except Exception as e:
            print(f"Error generating embeddings: {e}")
            raise

    async def is_healthy(self) -> bool:
        """
        Check if Ollama server is reachable.

        Returns:
            True if server responds, False otherwise.
        """
        try:
            client = await self._get_client()
            await client.list()
            return True
        except Exception:
            return False

    async def get_model_info(self, model: str) -> Any:
        """
        Get information about a specific model.

        Args:
            model: Model name

        Returns:
            Model info object or None if not found.
        """
        try:
            client = await self._get_client()
            return await client.show(model)
        except Exception:
            return None
