import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any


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
                "INSERT INTO interactions (role, content) VALUES (?, ?)",
                (role, content)
            )
            return cursor.lastrowid or 0

    def add_embedding(self, content_id: int, vector: bytes, model: str) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO embeddings (content_id, vector, model) VALUES (?, ?, ?)",
                (content_id, vector, model)
            )

    def add_wisdom(self, fact: str, source_id: int | None = None) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO wisdom (fact, source_id) VALUES (?, ?)",
                (fact, source_id)
            )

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
                (f"%{query}%", limit)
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
                (limit,)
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
