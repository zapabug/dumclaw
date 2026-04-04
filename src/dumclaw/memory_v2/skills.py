"""
Memory Cron Skills - Scheduled Memory Operations

For Dumclaw cron system to call.
"""

from __future__ import annotations

from ..skills.base import BaseSkill, SkillResult, SkillScope


class EmbedNowSkill(BaseSkill):
    """Re-embed all raw memories. Use for weekly cron job."""

    @property
    def name(self) -> str:
        return "embed_memories"

    @property
    def description(self) -> str:
        return "Re-embed all raw memories. Improves search quality. Use weekly."

    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"agent", "pro"}, category="memory")

    async def execute(self, session_id: str = "", limit: int = 0, **kwargs: object) -> SkillResult:
        from ..memory_v2 import get_memory_manager

        try:
            manager = get_memory_manager()
            count = manager.embed_raw(
                session_id=session_id or None,
                limit=limit or None,
            )
            stats = manager.get_stats()
            return SkillResult(
                success=True,
                message=f"Embedded {count} memories. Total: {stats.embedding_count} embeddings.",
            )
        except Exception as e:
            return SkillResult(success=False, message=f"Embedding failed: {e}")


class MemoryStatsSkill(BaseSkill):
    """Get memory storage statistics."""

    @property
    def name(self) -> str:
        return "memory_stats"

    @property
    def description(self) -> str:
        return "Get memory storage statistics"

    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"dum", "agent", "pro"}, category="memory")

    async def execute(self, **kwargs: object) -> SkillResult:
        from ..memory_v2 import get_memory_manager

        try:
            manager = get_memory_manager()
            stats = manager.get_stats()

            output = (
                f"Memory Statistics:\n"
                f"- Raw entries: {stats.raw_entries} ({stats.raw_sessions} sessions)\n"
                f"- Embeddings: {stats.embedding_count} ({stats.embedding_sessions} sessions)\n"
                f"- Encrypted: {'Yes' if stats.is_encrypted else 'No'}"
            )
            return SkillResult(success=True, message=output)
        except Exception as e:
            return SkillResult(success=False, message=f"Failed to get stats: {e}")


class MemorySearchSkill(BaseSkill):
    """Search memories semantically."""

    @property
    def name(self) -> str:
        return "memory_search"

    @property
    def description(self) -> str:
        return "Search memories semantically by query"

    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"dum", "agent", "pro"}, category="memory")

    async def execute(self, query: str = "", limit: int = 5, **kwargs: object) -> SkillResult:
        from ..memory_v2 import get_memory_manager

        if not query:
            return SkillResult(success=False, message="Query is required")

        try:
            manager = get_memory_manager()
            results = manager.search(query, limit)

            if not results:
                return SkillResult(success=True, message="No memories found")

            lines = [f"Found {len(results)} memories:\n"]
            for i, r in enumerate(results, 1):
                content = str(r.get("content", ""))[:150]
                sim_raw = r.get("similarity", 0)
                sim = float(sim_raw) if isinstance(sim_raw, (int, float)) else 0.0
                role = str(r.get("role", ""))
                lines.append(f"{i}. [{role}] {content}... (match: {sim})")

            return SkillResult(success=True, message="\n".join(lines))
        except Exception as e:
            return SkillResult(success=False, message=f"Search failed: {e}")


def get_embed_now_skill() -> EmbedNowSkill:
    return EmbedNowSkill()


def get_memory_stats_skill() -> MemoryStatsSkill:
    return MemoryStatsSkill()


def get_memory_search_skill() -> MemorySearchSkill:
    return MemorySearchSkill()
