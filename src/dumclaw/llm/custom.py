"""
Custom LLM Client for OpenAI-compatible APIs.

Used for PRO tier with cloud endpoints like Routstr, OpenRouter, Groq, etc.
"""

from typing import Any

import requests


class CustomLLMClient:
    """Client for OpenAI-compatible API endpoints."""

    def __init__(self, endpoint: str, api_key: str | None = None):
        """
        Initialize custom LLM client.

        Args:
            endpoint: Base URL of the API (e.g., 'https://api.routstr.io')
            api_key: Optional API key for authentication
        """
        self.endpoint = endpoint.rstrip("/")
        self.api_key = api_key
        self._headers = {"Content-Type": "application/json"}
        if api_key:
            self._headers["Authorization"] = f"Bearer {api_key}"

    def list_models(self) -> list[dict[str, Any]]:
        """
        List available models from the endpoint.

        Returns:
            List of model info dictionaries.
        """
        try:
            response = requests.get(
                f"{self.endpoint}/models",
                headers=self._headers,
                timeout=10,
            )
            if response.status_code == 200:
                data = response.json()
                models = data.get("data", [])
                return [
                    {
                        "name": m.get("id", ""),
                        "owned_by": m.get("owned_by", ""),
                        "created": m.get("created", 0),
                    }
                    for m in models
                ]
            return []
        except Exception as e:
            print(f"Error listing models: {e}")
            return []

    def chat(
        self,
        model: str,
        messages: list[dict[str, str]],
        stream: bool = False,
        tools: list[Any] | None = None,
    ) -> dict[str, Any]:
        """
        Send a chat message and get a response.

        Args:
            model: Model name (e.g., 'gpt-4', 'llama3.1')
            messages: List of message dicts with 'role' and 'content'
            stream: Enable streaming responses
            tools: List of tool definitions (OpenAI format)

        Returns:
            Response dict with 'message' containing 'content'.
        """
        try:
            payload: dict[str, Any] = {
                "model": model,
                "messages": messages,
                "stream": stream,
            }
            if tools:
                payload["tools"] = tools

            response = requests.post(
                f"{self.endpoint}/chat/completions",
                headers=self._headers,
                json=payload,
                timeout=60,
            )

            if response.status_code == 200:
                data = response.json()
                return {
                    "message": {
                        "role": data["choices"][0]["message"]["role"],
                        "content": data["choices"][0]["message"]["content"],
                    },
                    "model": data.get("model", model),
                    "usage": data.get("usage", {}),
                    "tool_calls": data["choices"][0]["message"].get("tool_calls", []),
                }
            else:
                error_msg = response.text
                raise Exception(f"API error {response.status_code}: {error_msg}")

        except requests.exceptions.Timeout as err:
            raise Exception("Request timed out") from err
        except Exception as err:
            print(f"Error calling custom endpoint: {err}")
            raise

    def is_healthy(self) -> bool:
        """
        Check if endpoint is reachable.

        Returns:
            True if server responds, False otherwise.
        """
        try:
            response = requests.get(
                f"{self.endpoint}/models",
                headers=self._headers,
                timeout=5,
            )
            return response.status_code == 200
        except Exception:
            return False
