"""
Dumclaw Agent Runtime

Main agent that coordinates LLM, memory, and skills.
"""

from typing import TYPE_CHECKING, Any

from ..skills import (
    execute_skill,
    get_all_skills,
    get_tools_functions,
    initialize_skills,
)

if TYPE_CHECKING:
    from ..config import Config
    from ..llm.ollama import OllamaClient
    from ..memory.encrypted_store import EncryptedMemoryStore
    from .tier import ModelInfo


class DumclawAgent:
    """
    Main Dumclaw agent.

    Coordinates LLM, memory, and skills to respond to user messages.
    """

    def __init__(
        self,
        config: "Config",
        llm_client: "OllamaClient",
        memory_store: "EncryptedMemoryStore | None" = None,
    ):
        self.config = config
        self.llm_client = llm_client
        self.memory_store = memory_store
        self._skills_initialized = False

    def _ensure_skills_initialized(self):
        """Initialize skills if not already done."""
        if not self._skills_initialized:
            initialize_skills()
            self._skills_initialized = True

    def get_tools(self) -> list[Any]:
        """Get tool functions for Ollama (2024-2026 approach)."""
        self._ensure_skills_initialized()
        return get_tools_functions()

    async def chat(
        self,
        message: str,
        use_tools: bool = True,
        max_tool_calls: int = 5,
    ) -> str:
        """
        Process a chat message.

        Args:
            message: User message
            use_tools: Whether to enable skill execution
            max_tool_calls: Maximum number of tool calls per message

        Returns:
            Agent response string
        """
        self._ensure_skills_initialized()

        messages = [
            {"role": "system", "content": self._get_system_prompt()},
            {"role": "user", "content": message},
        ]

        if not use_tools:
            response = await self.llm_client.chat(
                model=self.config.get("llm.model", "granite4:1b"),
                messages=messages,
            )
            return response.message.content if hasattr(response, "message") else str(response)

        tools = self.get_tools()
        tool_calls = 0

        while tool_calls < max_tool_calls:
            response = await self.llm_client.chat(
                model=self.config.get("llm.model", "granite4:1b"),
                messages=messages,
                tools=tools if tools else None,
            )

            response_content = (
                response.message.content if hasattr(response, "message") else str(response)
            )

            tool_calls_attr = getattr(response.message, "tool_calls", []) or []
            if not tool_calls_attr:
                return response_content

            tool_calls += 1

            for tool_call in tool_calls_attr:
                function = tool_call.function
                name = function.name
                args = function.arguments

                if isinstance(args, str):
                    import json

                    args = json.loads(args)

                result = await execute_skill(name, **args)

                messages.append(
                    {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": tool_call.id,
                                "type": "function",
                                "function": {
                                    "name": name,
                                    "arguments": json.dumps(args)
                                    if isinstance(args, dict)
                                    else args,
                                },
                            }
                        ],
                    }
                )

                messages.append(
                    {
                        "role": "tool",
                        "tool_name": name,
                        "content": result.message,
                    }
                )

        final_response = await self.llm_client.chat(
            model=self.config.get("llm.model", "granite4:1b"),
            messages=messages,
        )

        return (
            final_response.message.content
            if hasattr(final_response, "message")
            else str(final_response)
        )

    def _get_system_prompt(self) -> str:
        """Get system prompt for the agent."""
        name = self.config.get("agent.name", "Dumclaw")
        persona = self.config.get("agent.persona", "grumpy")

        self._ensure_skills_initialized()
        skills = get_all_skills()
        skill_descriptions = "\n".join([f"- {s.name}: {s.description}" for s in skills])

        return f"""You are {name}, an AI assistant with the following personality: {persona}.

You have access to the following skills/tools:
{skill_descriptions}

When a user asks you to do something that matches a skill, use the appropriate tool.

If a skill fails, tell the user what went wrong and suggest alternatives.
"""

    def get_model_info(self) -> "ModelInfo":
        from .tier import ModelDetector

        detector = ModelDetector()
        return detector.detect(self.config.get("llm.model", "granite4:1b"))
