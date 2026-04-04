"""
Memory Manager - Orchestrates Memory System

Memory Flow:
1. Session starts → create temp session
2. Store in temp (unencrypted) during session
3. Session ends → embed temp files → clear temp
4. Also store permanent copy in raw (encrypted)
5. Embeddings are derived, can be regenerated
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from .embedding_store import EmbeddingStore, get_embedding_store
from .raw_store import RawStore, get_raw_store
from .session_temp import SessionTemp, get_session_temp


@dataclass
class MemoryStats:
    raw_entries: int
    raw_sessions: int
    embedding_count: int
    embedding_sessions: int
    is_encrypted: bool


class MemoryManager:
    """
    Coordinates raw + temp + embedding stores.

    Memory Flow:
    1. start_session() - Creates temp session
    2. store(role, content) - Stores in temp + raw
    3. end_session() - Embeds temp → clears temp
    4. search() / keyword_search() - Query memories
    """

    def __init__(
        self,
        raw_store: RawStore | None = None,
        session_temp: SessionTemp | None = None,
        embedding_store: EmbeddingStore | None = None,
    ):
        self.raw = raw_store or get_raw_store()
        self.temp = session_temp or get_session_temp()
        self.embed = embedding_store or get_embedding_store()
        self._current_session: str | None = None

    def set_key(self, key: bytes) -> None:
        """Set encryption key. Called on unlock."""
        self.raw.set_key(key)

    def has_key(self) -> bool:
        return self.raw.has_key()

    def start_session(self, session_id: str | None = None) -> str:
        """Start a new memory session."""
        if session_id is None:
            session_id = f"session_{uuid.uuid4().hex[:8]}"
        self._current_session = session_id
        self.temp.start_session(session_id)
        return session_id

    def store(
        self,
        role: str,
        content: str,
        embed_now: bool = False,
    ) -> str:
        """
        Store content in memory.

        - Stores in temp (unencrypted, for current session)
        - Stores in raw (encrypted if key set, permanent)
        - Optionally embeds immediately
        """
        if not self._current_session:
            self.start_session()

        temp_entry = self.temp.store(role, content)

        session_id = self._current_session or "default"
        raw_id = self.raw.store(
            role=role,
            content=content,
            session_id=session_id,
        )

        if embed_now:
            self.embed.embed_file(
                temp_entry.file_path,
                content_id=raw_id,
                session_id=session_id,
            )

        return raw_id

    def store_batch(
        self,
        entries: list[tuple[str, str]],
        embed_now: bool = False,
    ) -> list[str]:
        """Store multiple entries."""
        if not self._current_session:
            self.start_session()

        temp_entries = self.temp.store_batch(entries)
        session_id = self._current_session or "default"
        raw_ids = self.raw.store_batch(entries, session_id)

        if embed_now:
            file_paths = [e.file_path for e in temp_entries]
            self.embed.embed_files(file_paths, session_id)

        return raw_ids

    def end_session(self) -> dict[str, object]:
        """
        End session: embed temp files, then clear temp.

        RAW DATA REMAINS - only temp is cleared.
        """
        if not self._current_session:
            return {"status": "no_session"}

        file_paths = self.temp.get_file_paths()
        embedded_count = self.embed.embed_files(file_paths, self._current_session)

        self.temp.finalize()

        result = {
            "status": "success",
            "session_id": self._current_session,
            "files_embedded": embedded_count,
            "temp_cleared": True,
            "raw_preserved": True,
        }

        self._current_session = None
        return result

    def embed_raw(
        self,
        session_id: str | None = None,
        limit: int | None = None,
    ) -> int:
        """
        Re-embed raw entries.
        Use for: weekly cron job, improving embeddings with bigger model.
        """
        entries: list[dict[str, str | float]] = []
        for entry in self.raw.iter_entries():
            if session_id and entry.session_id != session_id:
                continue
            entries.append(
                {
                    "id": entry.id,
                    "role": entry.role,
                    "content": entry.content,
                    "timestamp": entry.timestamp,
                }
            )
            if limit and len(entries) >= limit:
                break

        return self.embed.embed_raw_entries(entries, session_id or "batch")

    def search(self, query: str, limit: int = 5) -> list[dict[str, object]]:
        """Semantic search through embeddings."""
        results = self.embed.search(query, limit)
        return [
            {
                "content": r[0].get("source_text", ""),
                "role": r[0].get("role", ""),
                "timestamp": r[0].get("timestamp", 0),
                "session_id": r[0].get("session_id", ""),
                "similarity": round(r[1], 3),
            }
            for r in results
        ]

    def keyword_search(self, query: str, limit: int = 10) -> list[dict[str, object]]:
        """Keyword search fallback."""
        return self.embed.keyword_search(query, limit)

    def get_recent_raw(self, limit: int = 20) -> list[dict[str, object]]:
        """Get recent raw entries."""
        entries = self.raw.get_recent(limit)
        return [
            {
                "id": e.id,
                "role": e.role,
                "content": e.content,
                "timestamp": e.timestamp,
                "session_id": e.session_id,
            }
            for e in entries
        ]

    def get_stats(self) -> MemoryStats:
        """Get memory statistics."""
        raw_stats = self.raw.get_stats()
        embed_stats = self.embed.get_stats()

        return MemoryStats(
            raw_entries=int(raw_stats["total_entries"]),
            raw_sessions=int(raw_stats["sessions"]),
            embedding_count=int(embed_stats["total_embeddings"]),
            embedding_sessions=int(embed_stats["sessions"]),
            is_encrypted=bool(raw_stats["encrypted"]),
        )

    @property
    def current_session(self) -> str | None:
        return self._current_session


_memory_manager: MemoryManager | None = None


def get_memory_manager() -> MemoryManager:
    global _memory_manager
    if _memory_manager is None:
        _memory_manager = MemoryManager()
    return _memory_manager


def reset_memory_manager() -> None:
    global _memory_manager
    _memory_manager = None
