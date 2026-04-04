"""
Dumclaw Agent Runtime

Main agent that coordinates LLM, memory, and skills.
Uses brain/ module for intent routing and tool selection.
"""

from typing import TYPE_CHECKING, Any, cast

from ..brain import DUMRouter
from ..skills import (
    SkillResult,
    execute_skill,
    get_all_skills,
    get_tools_functions,
    initialize_skills,
)
from .parsers.dum_parser import DumOutputParser
from .skill_retriever import SkillRetriever

if TYPE_CHECKING:
    from ..config import Config
    from ..llm.ollama import OllamaClient
    from ..memory.encrypted_store import EncryptedMemoryStore
    from .tier import ModelInfo


class DumclawAgent:
    """
    Main Dumclaw agent.

    Coordinates LLM, memory, and skills to respond to user messages.
    Uses brain/ module for intent routing and tool selection.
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
        self.skill_retriever = SkillRetriever(config)
        self.parser = DumOutputParser()
        self._init_brain()

    def _init_brain(self) -> None:
        """Initialize brain module (DUM router)."""
        self._ensure_skills_initialized()
        skill_names = [s.name for s in get_all_skills()]
        self.router = DUMRouter(available_tools=skill_names)

    def _ensure_skills_initialized(self) -> None:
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
        npub: str | None = None,
    ) -> str:
        """
        Process a chat message.

        Routes to appropriate mode handler based on config.
        Uses brain/ DUM router for intent classification and tool selection.

        Args:
            message: User message
            use_tools: Whether to enable skill execution
            max_tool_calls: Maximum number of tool calls per message
            npub: npub of the sender (for permission checking)

        Returns:
            Agent response string
        """
        self._ensure_skills_initialized()

        if not use_tools:
            return await self._chat_no_tools(message)

        mode = self.config.get("llm.tier", "agent")

        if mode == "dum":
            return await self.chat_dum(message, npub=npub)
        elif mode == "agent":
            return await self._chat_agent(message, max_tool_calls, npub=npub)
        elif mode == "pro":
            return await self._chat_pro(message, npub=npub)
        else:
            return await self._chat_agent(message, max_tool_calls, npub=npub)

    async def _chat_agent(self, message: str, max_tool_calls: int, npub: str | None = None) -> str:
        """Agent mode: Native tool calling with minimal skill presentation."""
        if self.config.get("skills.minimal_presentation", True):
            return await self._chat_minimal(message, max_tool_calls, npub=npub)
        return await self._chat_full(message, max_tool_calls, npub=npub)

    async def _chat_pro(self, message: str, npub: str | None = None) -> str:
        """Pro mode: Route based on config (future: CVMI/cloud)."""
        return await self._chat_agent(message, max_tool_calls=3, npub=npub)

    async def _chat_no_tools(self, message: str) -> str:
        """Chat without tools."""
        system_hint = self._get_system_prompt()
        messages = [
            {"role": "system", "content": system_hint},
            {"role": "user", "content": message},
        ]
        response = self.llm_client.chat(
            model=str(self.config.get("llm.model", "granite4:1b")),
            messages=messages,
        )
        return str(response.get("message", {}).get("content", "")) if response else ""

    async def _chat_minimal(
        self, message: str, max_tool_calls: int, npub: str | None = None
    ) -> str:
        """Chat with minimal skill presentation (3-4 skills) using DUM router."""
        route_output = self.router.process(message)
        skill_names = route_output.tool_selection

        if not skill_names:
            return await self._chat_no_tools(message)

        system_hint = self.skill_retriever.get_system_hint(message)

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_hint},
            {"role": "user", "content": message},
        ]

        all_tools = self.get_tools()
        tools = [t for t in all_tools if getattr(t, "__name__", "") in skill_names]
        tool_calls = 0

        while tool_calls < max_tool_calls:
            response: dict[str, Any] = self.llm_client.chat(
                model=str(self.config.get("llm.model", "granite4:1b")),
                messages=messages,
                tools=tools if tools else None,
            )

            msg: dict[str, Any] = response.get("message", {}) or {}
            response_content = str(msg.get("content", ""))
            tool_calls_attr: list[dict[str, Any]] = msg.get("tool_calls", []) or []
            if not tool_calls_attr:
                return response_content

            tool_calls += 1

            for tool_call in tool_calls_attr:
                function = tool_call.get("function", {})
                name = function.get("name", "")
                args = function.get("arguments", {})

                if isinstance(args, str):
                    import json

                    args = json.loads(args)

                result = await execute_skill(name, **args)

                messages.append(
                    {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": [
                            {
                                "id": str(tool_call.get("id", "")),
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
                        "tool_call_id": str(tool_call.get("id", "")),
                        "content": result.message,
                    }
                )

        final_response = self.llm_client.chat(
            model=str(self.config.get("llm.model", "granite4:1b")),
            messages=messages,
        )

        return str(final_response.get("message", {}).get("content", ""))

    async def _chat_full(self, message: str, max_tool_calls: int, npub: str | None = None) -> str:
        """Full skill presentation (all skills with descriptions)."""
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self._get_system_prompt()},
            {"role": "user", "content": message},
        ]

        tools = self.get_tools()
        tool_calls = 0

        while tool_calls < max_tool_calls:
            response = self.llm_client.chat(
                model=str(self.config.get("llm.model", "granite4:1b")),
                messages=messages,
                tools=tools if tools else None,
            )

            msg = cast(dict[str, Any], response.get("message", {})) or {}
            response_content = str(msg.get("content", ""))
            tool_calls_attr = cast(list[dict[str, Any]], msg.get("tool_calls", [])) or []
            if not tool_calls_attr:
                return response_content

            tool_calls += 1

            for tool_call in tool_calls_attr:
                function = tool_call.get("function", {})
                name = str(function.get("name", ""))
                args = function.get("arguments", {})

                if isinstance(args, str):
                    import json

                    args = json.loads(args)

                result = await execute_skill(name, **args)

                messages.append(
                    {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": [
                            {
                                "id": str(tool_call.get("id", "")),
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
                        "tool_call_id": str(tool_call.get("id", "")),
                        "content": result.message,
                    }
                )

        final_response = self.llm_client.chat(
            model=str(self.config.get("llm.model", "granite4:1b")),
            messages=messages,
        )

        return str(final_response.get("message", {}).get("content", ""))

    async def chat_dum(self, message: str, npub: str | None = None) -> str:
        """Dum mode: Minimal context, Gerald's voice.

        Uses DUM router for intent classification and tool selection.
        Model outputs JSON, Python parses and executes skill,
        then Gerald speaks the result.
        """
        route_output = self.router.process(message)

        if route_output.mode == "dum" and not route_output.tool_selection:
            return await self._chat_no_tools(message)

        system_hint = self.skill_retriever.get_system_hint(message)

        messages = [
            {"role": "system", "content": system_hint},
            {"role": "user", "content": message},
        ]

        response = self.llm_client.chat(
            model=str(self.config.get("llm.model_dum", "granite4:350m")),
            messages=messages,
        )

        action_data = self.parser.parse(str(response.get("content", "")))

        if action_data:
            valid, error = self.parser.validate(action_data)
            if valid:
                action = action_data.pop("action")
                result = await execute_skill(action, **action_data)
                return await self._gerald_response(result, action)
            return error or "Invalid request"

        return str(response.get("content", ""))

    async def _gerald_response(self, result: "SkillResult", action: str) -> str:
        """Gerald speaks (final response)."""
        name = self.config.get("agent.name", "Gerald")
        persona = self.config.get("agent.persona", "grumpy")

        system_hint = f"""You are {name}, a {persona} AI assistant.

'{action}' completed. Result: {result.message}

Respond briefly in your voice."""

        messages = [
            {"role": "system", "content": system_hint},
            {"role": "user", "content": "Acknowledge the result."},
        ]

        response = self.llm_client.chat(
            model=str(self.config.get("llm.model_dum", "granite4:350m")),
            messages=messages,
        )

        return str(response.get("content", ""))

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
