import pickle
import sqlite3
from pathlib import Path
from typing import Any

try:
    import numpy as np

    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if HAS_NUMPY:
        a_arr = np.array(a)
        b_arr = np.array(b)
        return float(np.dot(a_arr, b_arr) / (np.linalg.norm(a_arr) * np.linalg.norm(b_arr)))
    dot_product = sum(x * y for x, y in zip(a, b, strict=True))
    magnitude_a = sum(x * x for x in a) ** 0.5
    magnitude_b = sum(x * x for x in b) ** 0.5
    return dot_product / (magnitude_a * magnitude_b) if magnitude_a and magnitude_b else 0.0


class MemoryDatabase:
    def __init__(self, db_path: str = ".dumclaw/memory.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS interactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS embeddings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content_id INTEGER,
                    vector BLOB,
                    model TEXT,
                    FOREIGN KEY (content_id) REFERENCES interactions(id)
                );

                CREATE TABLE IF NOT EXISTS wisdom (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fact TEXT NOT NULL,
                    source_id INTEGER,
                    extracted_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (source_id) REFERENCES interactions(id)
                );

                CREATE INDEX IF NOT EXISTS idx_interactions_timestamp ON interactions(timestamp);
                CREATE INDEX IF NOT EXISTS idx_wisdom_extracted ON wisdom(extracted_at);
            """)

    def add_interaction(self, role: str, content: str) -> int:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "INSERT INTO interactions (role, content) VALUES (?, ?)", (role, content)
            )
            return cursor.lastrowid or 0

    def add_embedding(self, content_id: int, vector: bytes, model: str) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO embeddings (content_id, vector, model) VALUES (?, ?, ?)",
                (content_id, vector, model),
            )

    def add_wisdom(self, fact: str, source_id: int | None = None) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("INSERT INTO wisdom (fact, source_id) VALUES (?, ?)", (fact, source_id))

    def search(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT id, role, content, timestamp
                FROM interactions
                WHERE content LIKE ?
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (f"%{query}%", limit),
            )
            return [dict(row) for row in cursor.fetchall()]

    def get_memories_for_context(self, limit: int = 10) -> list[dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT fact, extracted_at FROM wisdom
                ORDER BY extracted_at DESC LIMIT ?
                """,
                (limit,),
            )
            return [dict(row) for row in cursor.fetchall()]

    def get_stats(self) -> dict[str, int]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT
                    (SELECT COUNT(*) FROM interactions) as interactions,
                    (SELECT COUNT(*) FROM embeddings) as embeddings,
                    (SELECT COUNT(*) FROM wisdom) as wisdom
            """)
            row = cursor.fetchone()
            return {
                "interactions": row[0],
                "embeddings": row[1],
                "wisdom": row[2],
            }

    def get_interaction(self, content_id: int) -> dict[str, Any] | None:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT id, role, content, timestamp FROM interactions WHERE id = ?", (content_id,)
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def search_by_embedding(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        from .embedding import embed

        query_vector = embed(query)
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT e.content_id, e.vector, i.role, i.timestamp FROM embeddings e JOIN interactions i ON e.content_id = i.id",
            )
            rows = cursor.fetchall()

        results = []
        for row in rows:
            stored_vector = pickle.loads(row["vector"])
            similarity = cosine_similarity(query_vector, stored_vector)
            results.append(
                {
                    "id": row["content_id"],
                    "role": row["role"],
                    "content": "",  # Encrypted - let caller decrypt
                    "timestamp": row["timestamp"],
                    "similarity": similarity,
                }
            )

        results.sort(key=lambda x: x["similarity"], reverse=True)
        return results[:limit]
