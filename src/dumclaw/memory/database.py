"""
Dumclaw v2 - Memory Database
SQLite-based interaction storage and embeddings
"""

import sqlite3
import json
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Dict, Any

from dumclaw.config import Config

BOLD = "\033[1m"
RESET = "\033[0m"

@dataclass
class Interaction:
    """Represents a user-agent interaction."""
    id: Optional[int]
    timestamp: str
    session_id: str
    user_message: str
    agent_response: str
    intent: str
    tools_used: List[str]
    success: bool

@dataclass
class Workaround:
    """Represents a discovered workaround."""
    id: Optional[int]
    category: str
    title: str
    problem: str
    solution: str
    code_snippet: str
    success_rating: int
    times_used: int
    times_succeeded: int
    published_to_cvm: bool
    price_sats: int

class MemoryDB:
    """SQLite-based memory storage."""
    
    def __init__(self, db_path: Optional[Path] = None):
        if db_path:
            self.db_path = db_path
        else:
            cfg = Config.load()
            self.db_path = cfg.get_path("data") / "memory.db"
        
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
    
    def _init_db(self):
        """Initialize database schema."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Interactions table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS interactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                session_id TEXT NOT NULL,
                user_message TEXT NOT NULL,
                agent_response TEXT,
                intent TEXT,
                tools_used TEXT,
                success BOOLEAN DEFAULT 1,
                embedding_id INTEGER
            )
        """)
        
        # Embeddings table (placeholder for vector storage)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS embeddings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                interaction_id INTEGER REFERENCES interactions(id),
                content_hash TEXT,
                vector BLOB,
                model TEXT,
                dimension INTEGER,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Workarounds table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS workarounds (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                interaction_id INTEGER REFERENCES interactions(id),
                category TEXT NOT NULL,
                title TEXT NOT NULL,
                problem TEXT,
                solution TEXT,
                code_snippet TEXT,
                success_rating INTEGER DEFAULT 3,
                times_used INTEGER DEFAULT 0,
                times_succeeded INTEGER DEFAULT 0,
                published_to_cvm BOOLEAN DEFAULT 0,
                cashu_mint_url TEXT,
                price_sats INTEGER DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Preferences table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS preferences (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Indexes
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_timestamp ON interactions(timestamp)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_category ON workarounds(category)")
        
        conn.commit()
        conn.close()
    
    def add_interaction(
        self,
        session_id: str,
        user_message: str,
        agent_response: str = "",
        intent: str = "",
        tools_used: List[str] = None,
        success: bool = True
    ) -> int:
        """Add a new interaction."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO interactions 
            (session_id, user_message, agent_response, intent, tools_used, success)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            session_id,
            user_message,
            agent_response,
            intent,
            json.dumps(tools_used or []),
            success
        ))
        
        interaction_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return interaction_id
    
    def add_workaround(
        self,
        category: str,
        title: str,
        problem: str = "",
        solution: str = "",
        code_snippet: str = "",
        success_rating: int = 3
    ) -> int:
        """Add a new workaround."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO workarounds 
            (category, title, problem, solution, code_snippet, success_rating)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (category, title, problem, solution, code_snippet, success_rating))
        
        workaround_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return workaround_id
    
    def get_workarounds(self, category: Optional[str] = None) -> List[Workaround]:
        """Get all workarounds, optionally filtered by category."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        if category:
            cursor.execute("SELECT * FROM workarounds WHERE category = ?", (category,))
        else:
            cursor.execute("SELECT * FROM workarounds")
        
        rows = cursor.fetchall()
        conn.close()
        
        return [
            Workaround(
                id=row["id"],
                category=row["category"],
                title=row["title"],
                problem=row["problem"],
                solution=row["solution"],
                code_snippet=row["code_snippet"],
                success_rating=row["success_rating"],
                times_used=row["times_used"],
                times_succeeded=row["times_succeeded"],
                published_to_cvm=bool(row["published_to_cvm"]),
                price_sats=row["price_sats"]
            )
            for row in rows
        ]
    
    def set_preference(self, key: str, value: str):
        """Set a preference value."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT OR REPLACE INTO preferences (key, value, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
        """, (key, value))
        
        conn.commit()
        conn.close()
    
    def get_preference(self, key: str, default: str = None) -> Optional[str]:
        """Get a preference value."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT value FROM preferences WHERE key = ?", (key,))
        row = cursor.fetchone()
        conn.close()
        
        return row[0] if row else default
    
    def search(self, query: str):
        """Search interactions (placeholder for vector search)."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Simple text search for now
        cursor.execute("""
            SELECT * FROM interactions 
            WHERE user_message LIKE ? OR agent_response LIKE ?
            ORDER BY timestamp DESC
            LIMIT 50
        """, (f"%{query}%", f"%{query}%"))
        
        rows = cursor.fetchall()
        conn.close()
        
        print(f"\nFound {len(rows)} matching interactions:\n")
        for row in rows:
            print(f"[{row['timestamp']}]")
            print(f"  User: {row['user_message'][:100]}...")
            print()
    
    def show_stats(self):
        """Show memory statistics."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM interactions")
        interactions_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM workarounds")
        workarounds_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM embeddings")
        embeddings_count = cursor.fetchone()[0]
        
        conn.close()
        
        print(f"""
{BOLD}Memory Statistics{RESET}
{'=' * 40}
Interactions: {interactions_count}
Workarounds: {workarounds_count}
Embeddings:  {embeddings_count}
""")
    
    def export(self, file_path: str):
        """Export memory to JSON (placeholder)."""
        print(f"Exporting to {file_path}...")
        print("Export not yet implemented.")
    
    def import_data(self, file_path: str):
        """Import memory from JSON (placeholder)."""
        print(f"Importing from {file_path}...")
        print("Import not yet implemented.")


def get_db() -> MemoryDB:
    """Convenience function to get database instance."""
    return MemoryDB()
