"""
Embedding Store - Derived Memory

Embeddings are:
- Created from temp files
- Can be regenerated from raw
- Embedder never has persistent key access
- Can be improved with bigger models
"""

from __future__ import annotations

import pickle
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from ..memory.embedding import embed


class EmbeddingStats(TypedDict):
    total_embeddings: int
    sessions: int
    by_role: dict[str, int]


@dataclass
class EmbeddingEntry:
    content_id: str
    vector: list[float]
    source_text: str
    timestamp: float


class EmbeddingStore:
    """Store for embeddings. DERIVED from raw/temp data."""

    def __init__(self, db_path: str = ".dumclaw/memories/embeddings.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS embeddings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content_id TEXT UNIQUE NOT NULL,
                    vector BLOB NOT NULL,
                    source_text TEXT,
                    role TEXT,
                    timestamp REAL,
                    session_id TEXT
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_content_id ON embeddings(content_id)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_timestamp ON embeddings(timestamp)
            """)

    def _cosine_sim(self, a: list[float], b: list[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b, strict=True))
        norm_a = sum(x * x for x in a) ** 0.5
        norm_b = sum(x * x for x in b) ** 0.5
        return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0

    def embed_file(
        self, file_path: Path, content_id: str | None = None, session_id: str = "default"
    ) -> bool:
        """Embed a single file. Embedder NEVER has persistent keys."""
        try:
            content = file_path.read_text()
            if not content.strip():
                return False

            vector = embed(content)
            if not vector:
                return False

            if content_id is None:
                content_id = file_path.stem

            vector_bytes = pickle.dumps(vector)

            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO embeddings "
                    "(content_id, vector, source_text, role, timestamp, session_id) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (content_id, vector_bytes, content[:500], "session", self._now(), session_id),
                )
            return True
        except Exception as e:
            print(f"Embedding failed: {e}")
            return False

    def embed_files(self, file_paths: list[Path], session_id: str = "default") -> int:
        """Embed multiple files. Returns count of successful embeddings."""
        count = 0
        for fp in file_paths:
            if self.embed_file(fp, session_id=session_id):
                count += 1
        return count

    def embed_raw_entries(
        self, entries: list[dict[str, str | float]], session_id: str = "default"
    ) -> int:
        """Embed from raw entries. For re-embedding from permanent storage."""
        count = 0
        for entry in entries:
            try:
                content_raw = entry.get("content", "")
                content = content_raw if isinstance(content_raw, str) else str(content_raw)
                if not content.strip():
                    continue

                vector = embed(content)
                if not vector:
                    continue

                id_raw = entry.get("id", f"raw_{self._now()}")
                content_id = id_raw if isinstance(id_raw, str) else str(id_raw)
                role_raw = entry.get("role", "unknown")
                role = role_raw if isinstance(role_raw, str) else str(role_raw)
                timestamp_raw = entry.get("timestamp", self._now())
                timestamp = (
                    timestamp_raw if isinstance(timestamp_raw, (int, float)) else self._now()
                )

                vector_bytes = pickle.dumps(vector)

                with sqlite3.connect(self.db_path) as conn:
                    conn.execute(
                        "INSERT OR REPLACE INTO embeddings "
                        "(content_id, vector, source_text, role, timestamp, session_id) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        (content_id, vector_bytes, content[:500], role, timestamp, session_id),
                    )
                count += 1
            except Exception:
                continue
        return count

    def search(self, query: str, limit: int = 5) -> list[tuple[dict[str, object], float]]:
        """Search embeddings by semantic similarity."""
        try:
            query_vector = embed(query)
            if not query_vector:
                return []
        except Exception:
            return []

        results = []
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("SELECT * FROM embeddings")
            rows = cursor.fetchall()

        for row in rows:
            try:
                stored_vector = pickle.loads(row["vector"])
                similarity = self._cosine_sim(query_vector, stored_vector)
                results.append((dict(row), similarity))
            except Exception:
                continue

        results.sort(key=lambda x: x[1], reverse=True)
        return results[:limit]

    def keyword_search(self, query: str, limit: int = 10) -> list[dict[str, object]]:
        """Keyword fallback when embedding fails."""
        query_lower = query.lower()
        results = []
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM embeddings WHERE source_text LIKE ? LIMIT ?",
                (f"%{query_lower}%", limit),
            )
            for row in cursor:
                results.append(dict(row))
        return results

    def get_recent(self, limit: int = 10) -> list[dict[str, object]]:
        """Get most recent embeddings."""
        results = []
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM embeddings ORDER BY timestamp DESC LIMIT ?", (limit,)
            )
            for row in cursor:
                results.append(dict(row))
        return results

    def get_stats(self) -> EmbeddingStats:
        """Get embedding statistics."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT COUNT(*) as count FROM embeddings")
            count = cursor.fetchone()[0]

            cursor = conn.execute("SELECT COUNT(DISTINCT session_id) as sessions FROM embeddings")
            sessions = cursor.fetchone()[0]

            cursor = conn.execute("SELECT role, COUNT(*) as count FROM embeddings GROUP BY role")
            by_role: dict[str, int] = {row[0]: row[1] for row in cursor}

        return {
            "total_embeddings": count,
            "sessions": sessions,
            "by_role": by_role,
        }

    def clear_session(self, session_id: str) -> int:
        """Clear embeddings for a session (except raw permanent data)."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("DELETE FROM embeddings WHERE session_id = ?", (session_id,))
            return cursor.rowcount

    def _now(self) -> float:
        import time

        return time.time()


_embedding_store: EmbeddingStore | None = None


def get_embedding_store(db_path: str = ".dumclaw/memories/embeddings.db") -> EmbeddingStore:
    global _embedding_store
    if _embedding_store is None:
        _embedding_store = EmbeddingStore(db_path)
    return _embedding_store
