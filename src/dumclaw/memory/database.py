"""
Dumclaw v2 - Memory System
Stores conversations and enables semantic search.
"""

import sqlite3
import json
import time
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass

DEFAULT_DB_PATH = Path.home() / ".dumclaw" / "memory.db"


@dataclass
class MemoryEntry:
    """A memory entry."""
    id: int
    timestamp: str
    role: str  # "user" or "assistant"
    content: str
    embedding: Optional[List[float]] = None
    metadata: Optional[Dict] = None


class MemoryDB:
    """
    Local memory storage for Dumclaw.
    
    Stores conversations and enables semantic search via embeddings.
    """
    
    def __init__(self, db_path: str = None):
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
    
    def _init_db(self):
        """Initialize the database schema."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Conversations table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata TEXT
            )
        """)
        
        # Embeddings table (for vector search)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS embeddings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER,
                vector BLOB NOT NULL,
                model TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id)
            )
        """)
        
        # Index for faster lookups
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_timestamp 
            ON conversations(timestamp)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_role 
            ON conversations(role)
        """)
        
        conn.commit()
        conn.close()
    
    def add(self, role: str, content: str, metadata: Dict = None) -> int:
        """
        Add a conversation entry.
        
        Args:
            role: "user" or "assistant"
            content: The message content
            metadata: Optional metadata dict
            
        Returns:
            The entry ID
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO conversations (timestamp, role, content, metadata)
            VALUES (?, ?, ?, ?)
        """, (
            datetime.now().isoformat(),
            role,
            content,
            json.dumps(metadata) if metadata else None
        ))
        
        entry_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return entry_id
    
    def add_conversation_pair(self, user_msg: str, assistant_msg: str, embedder=None) -> int:
        """
        Store a user-assistant conversation pair with embedding.
        
        Args:
            user_msg: The user's message
            assistant_msg: Gerald's response
            embedder: Embedder instance (creates embedding if None)
            
        Returns:
            The conversation pair ID
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Store as a single entry with combined content for embedding
        combined = f"User: {user_msg}\nGerald: {assistant_msg}"
        timestamp = datetime.now().isoformat()
        
        cursor.execute("""
            INSERT INTO conversations (timestamp, role, content, metadata)
            VALUES (?, ?, ?, ?)
        """, (timestamp, "pair", combined, json.dumps({
            "user": user_msg,
            "assistant": assistant_msg
        })))
        
        pair_id = cursor.lastrowid
        
        # Create embedding for the pair
        if embedder:
            try:
                vector = embedder.embed(combined)
                if vector:
                    import struct
                    vector_bytes = struct.pack(f"{len(vector)}f", *vector)
                    cursor.execute("""
                        INSERT INTO embeddings (conversation_id, vector, model, created_at)
                        VALUES (?, ?, ?, ?)
                    """, (
                        pair_id,
                        vector_bytes,
                        "nomic-embed-text",
                        timestamp
                    ))
            except Exception:
                pass  # Embedding failed, but store the conversation anyway
        
        conn.commit()
        conn.close()
        
        return pair_id
    
    def add_user(self, content: str, metadata: Dict = None) -> int:
        """Add a user message."""
        return self.add("user", content, metadata)
    
    def add_assistant(self, content: str, metadata: Dict = None) -> int:
        """Add an assistant message."""
        return self.add("assistant", content, metadata)
    
    def add_embedding(self, conversation_id: int, vector: List[float], model: str = "nomic-embed-text"):
        """Store an embedding for a conversation entry."""
        import struct
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Convert list to bytes
        vector_bytes = struct.pack(f"{len(vector)}f", *vector)
        
        cursor.execute("""
            INSERT INTO embeddings (conversation_id, vector, model, created_at)
            VALUES (?, ?, ?, ?)
        """, (
            conversation_id,
            vector_bytes,
            model,
            datetime.now().isoformat()
        ))
        
        conn.commit()
        conn.close()
    
    def get_recent(self, limit: int = 20) -> List[MemoryEntry]:
        """Get recent conversation entries."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, timestamp, role, content, metadata
            FROM conversations
            ORDER BY timestamp DESC
            LIMIT ?
        """, (limit,))
        
        rows = cursor.fetchall()
        conn.close()
        
        entries = []
        for row in rows:
            entries.append(MemoryEntry(
                id=row["id"],
                timestamp=row["timestamp"],
                role=row["role"],
                content=row["content"],
                metadata=json.loads(row["metadata"]) if row["metadata"] else None
            ))
        
        return list(reversed(entries))
    
    def get_conversation_context(self, limit: int = 10) -> str:
        """Get recent conversation as a string for LLM context."""
        entries = self.get_recent(limit)
        
        context = []
        for entry in entries:
            role = "User" if entry.role == "user" else "Assistant"
            context.append(f"{role}: {entry.content}")
        
        return "\n".join(context)
    
    def search(self, query: str, embedder=None, limit: int = 5) -> List[Tuple[MemoryEntry, float]]:
        """
        Search memories by semantic similarity.
        
        Args:
            query: Text to search for
            embedder: Embedder instance (creates embedding if None)
            limit: Maximum results
            
        Returns:
            List of (MemoryEntry, similarity_score) tuples
        """
        if not embedder:
            try:
                from dumclaw.memory.embedding import get_embedder
                embedder = get_embedder()
            except Exception:
                pass
        
        if not embedder or not embedder.is_available():
            # Fall back to text search
            return self._text_search(query, limit)
        
        try:
            query_vector = embedder.embed(query)
            return self.search_similar(query_vector, limit)
        except Exception as e:
            print(f"Search error: {e}")
            return []
    
    def _text_search(self, query: str, limit: int = 5) -> List[Tuple[MemoryEntry, float]]:
        """Fallback text search when embeddings unavailable."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Simple LIKE search on content
        search_term = f"%{query}%"
        cursor.execute("""
            SELECT id, timestamp, role, content, metadata
            FROM conversations
            WHERE content LIKE ? OR metadata LIKE ?
            ORDER BY timestamp DESC
            LIMIT ?
        """, (search_term, search_term, limit))
        
        rows = cursor.fetchall()
        conn.close()
        
        results = []
        for row in rows:
            entry = MemoryEntry(
                id=row["id"],
                timestamp=row["timestamp"],
                role=row["role"],
                content=row["content"],
                metadata=json.loads(row["metadata"]) if row["metadata"] else None
            )
            results.append((entry, 0.7))  # Default score for text matches
        
        return results
    
    def search_similar(self, query_vector: List[float], limit: int = 5) -> List[Tuple[MemoryEntry, float]]:
        """
        Find similar entries using cosine similarity.
        
        Returns:
            List of (MemoryEntry, similarity_score) tuples
        """
        import struct
        import math
        
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT e.id, e.conversation_id, e.vector, c.timestamp, c.role, c.content, c.metadata
            FROM embeddings e
            JOIN conversations c ON e.conversation_id = c.id
        """)
        
        rows = cursor.fetchall()
        conn.close()
        
        # Calculate similarities
        similarities = []
        for row in rows:
            # Convert bytes back to list
            vector_bytes = row["vector"]
            vector_len = len(vector_bytes) // 4
            stored_vector = struct.unpack(f"{vector_len}f", vector_bytes)
            
            # Cosine similarity
            dot = sum(a * b for a, b in zip(query_vector, stored_vector))
            mag1 = math.sqrt(sum(a * a for a in query_vector))
            mag2 = math.sqrt(sum(a * a for a in stored_vector))
            
            if mag1 > 0 and mag2 > 0:
                similarity = dot / (mag1 * mag2)
            else:
                similarity = 0
            
            entry = MemoryEntry(
                id=row["conversation_id"],
                timestamp=row["timestamp"],
                role=row["role"],
                content=row["content"],
                metadata=json.loads(row["metadata"]) if row["metadata"] else None
            )
            
            similarities.append((entry, similarity))
        
        # Sort by similarity and return top results
        similarities.sort(key=lambda x: x[1], reverse=True)
        return similarities[:limit]
    
    def count(self) -> int:
        """Get total number of entries."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM conversations")
        count = cursor.fetchone()[0]
        conn.close()
        return count
    
    def show_stats(self):
        """Display memory statistics."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM conversations")
        total = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM conversations WHERE role = 'user'")
        user_msgs = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM conversations WHERE role = 'assistant'")
        assistant_msgs = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM embeddings")
        embeddings = cursor.fetchone()[0]
        
        cursor.execute("SELECT MIN(timestamp), MAX(timestamp) FROM conversations")
        dates = cursor.fetchone()
        
        conn.close()
        
        print(f"""
{BOLD}Memory Statistics{RESET}
{'=' * 40}
Total entries:     {total}
User messages:     {user_msgs}
Assistant replies:  {assistant_msgs}
Embeddings:        {embeddings}
First entry:      {dates[0] or 'None'}
Last entry:       {dates[1] or 'None'}
""")
    
    def export(self, filepath: str):
        """Export memory to JSON file."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT c.*, e.vector, e.model
            FROM conversations c
            LEFT JOIN embeddings e ON c.id = e.conversation_id
            ORDER BY c.timestamp
        """)
        
        rows = cursor.fetchall()
        conn.close()
        
        data = []
        for row in rows:
            entry = {
                "id": row["id"],
                "timestamp": row["timestamp"],
                "role": row["role"],
                "content": row["content"],
                "metadata": json.loads(row["metadata"]) if row["metadata"] else None,
                "has_embedding": row["vector"] is not None
            }
            data.append(entry)
        
        with open(filepath, "w") as f:
            json.dump({
                "version": 1,
                "exported_at": datetime.now().isoformat(),
                "entries": data
            }, f, indent=2)
        
        print(f"Exported {len(data)} entries to {filepath}")
    
    def import_data(self, filepath: str):
        """Import memory from JSON file."""
        with open(filepath) as f:
            data = json.load(f)
        
        entries = data.get("entries", [])
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        for entry in entries:
            cursor.execute("""
                INSERT INTO conversations (timestamp, role, content, metadata)
                VALUES (?, ?, ?, ?)
            """, (
                entry["timestamp"],
                entry["role"],
                entry["content"],
                json.dumps(entry["metadata"]) if entry.get("metadata") else None
            ))
        
        conn.commit()
        conn.close()
        
        print(f"Imported {len(entries)} entries from {filepath}")

    def get_memories_for_context(self, query: str, limit: int = 3) -> str:
        """
        Get relevant memories formatted for LLM context.
        
        Prefers conversation pairs (full context) over individual messages.
        
        Args:
            query: The user's query to find relevant memories
            limit: Number of memories to return
            
        Returns:
            Formatted string of relevant memories, or empty string if none found
        """
        # First try text search (finds pair entries)
        results = self._text_search(query, limit=limit)
        
        # If text search found pairs, use those
        pair_results = [(e, s) for e, s in results if e.role == "pair" and s > 0.5]
        
        if pair_results:
            memories = []
            for entry, score in pair_results:
                if entry.metadata and "user" in entry.metadata:
                    memories.append(
                        f"[{entry.timestamp[:10]}] "
                        f"You: {entry.metadata['user'][:200]}...\n"
                        f"  Gerald: {entry.metadata['assistant'][:200]}..."
                    )
            if memories:
                return "\n\n---\n\n".join(memories)
        
        # Fall back to semantic search
        results = self.search(query, limit=limit)
        
        if not results:
            return ""
        
        memories = []
        for entry, score in results:
            if score > 0.5:  # Only include if similarity > 0.5
                # Handle both "pair" entries and individual entries
                if entry.metadata and "user" in entry.metadata:
                    # Full conversation pair
                    memories.append(
                        f"[{entry.timestamp[:10]}] "
                        f"You: {entry.metadata['user'][:200]}...\n"
                        f"  Gerald: {entry.metadata['assistant'][:200]}..."
                    )
                else:
                    # Individual entry
                    role = "User" if entry.role == "user" else "Gerald"
                    memories.append(f"[{entry.timestamp[:10]}] {role}: {entry.content[:200]}")
        
        if not memories:
            return ""
        
        return "\n\n---\n\n".join(memories)


BOLD = "\033[1m"
RESET = "\033[0m"
