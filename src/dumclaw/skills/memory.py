"""
Memory skills for Dumclaw.

Provides LLM-accessible functions for searching and storing memories.
"""

from typing import Any

from ..memory.encrypted_store import EncryptedMemoryStore
from .base import BaseSkill, SkillResult


class MemorySearchSkill(BaseSkill):
    _admin_only = True

    @property
    def name(self) -> str:
        return "memory_search"

    @property
    def description(self) -> str:
        return "Search your memories for relevant context. Use this when the user asks about something you should remember or when you need information from past conversations."

    def get_parameters(self) -> dict[str, Any]:
        return {
            "query": {
                "type": "str",
                "description": "What to search for in your memories. Be specific - include names, places, or topics you're looking for.",
            },
            "limit": {
                "type": "integer",
                "description": "Maximum number of memories to return (default: 5)",
            },
        }

    def get_required_params(self) -> list[str]:
        return ["query"]

    async def execute(self, query: str, limit: int = 5) -> SkillResult:  # type: ignore[override]
        try:
            store = EncryptedMemoryStore()
            results = await store.search_memories(query, limit=limit)

            if not results:
                return SkillResult(
                    success=True,
                    message="No memories found matching that query.",
                )

            formatted = []
            for memory, _score in results:
                if memory.get("user"):
                    formatted.append(f"User: {memory['user']}")
                if memory.get("assistant"):
                    formatted.append(f"Assistant: {memory['assistant']}")
                if memory.get("timestamp"):
                    formatted.append(f"Time: {memory['timestamp']}")

            return SkillResult(
                success=True,
                message="\n".join(formatted),
                data={"count": len(results)},
            )
        except Exception as e:
            return SkillResult(
                success=False,
                message=f"Error searching memories: {str(e)}",
                error=str(e),
            )


class MemoryStoreSkill(BaseSkill):
    _admin_only = True

    @property
    def name(self) -> str:
        return "memory_store"

    @property
    def description(self) -> str:
        return "Store important information in your long-term memory. Use this to remember facts, preferences, or anything the user wants you to remember for future conversations."

    def get_parameters(self) -> dict[str, Any]:
        return {
            "content": {
                "type": "str",
                "description": "The information to remember. Include all relevant details the user wants you to recall later.",
            },
            "importance": {
                "type": "str",
                "description": "How important is this memory? (low, medium, high)",
                "enum": ["low", "medium", "high"],
            },
        }

    def get_required_params(self) -> list[str]:
        return ["content"]

    async def execute(self, content: str, importance: str = "medium") -> SkillResult:  # type: ignore[override]
        try:
            store = EncryptedMemoryStore()
            await store.store("memory", content)
            return SkillResult(
                success=True,
                message=f"Memory stored successfully (importance: {importance})",
                data={"content": content[:100] + "..." if len(content) > 100 else content},
            )
        except Exception as e:
            return SkillResult(
                success=False,
                message=f"Error storing memory: {str(e)}",
                error=str(e),
            )


_memory_search_skill: MemorySearchSkill | None = None
_memory_store_skill: MemoryStoreSkill | None = None


def get_memory_search_skill() -> MemorySearchSkill:
    global _memory_search_skill
    if _memory_search_skill is None:
        _memory_search_skill = MemorySearchSkill()
    return _memory_search_skill


def get_memory_store_skill() -> MemoryStoreSkill:
    global _memory_store_skill
    if _memory_store_skill is None:
        _memory_store_skill = MemoryStoreSkill()
    return _memory_store_skill
