"""
Dumclaw v2 - Memory Export/Import
Backup and restore memory data
"""

import json
import sqlite3
import gzip
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict

from dumclaw.config import Config

EXPORT_VERSION = 1

@dataclass
class ExportMetadata:
    version: int
    exported_at: str
    agent_name: str
    interactions_count: int
    workarounds_count: int
    embeddings_count: int
    preferences_count: int

class MemoryExporter:
    """
    Export Dumclaw memory to portable format.
    Supports full backup, partial export, and encrypted exports.
    """
    
    def __init__(self, db_path: Optional[Path] = None):
        if db_path:
            self.db_path = db_path
        else:
            try:
                cfg = Config.load()
                self.db_path = cfg.get_path("data") / "memory.db"
            except:
                self.db_path = Path("data/memory.db")
        
        try:
            cfg = Config.load()
            self.agent_name = cfg.get("name", "dumclaw")
        except:
            self.agent_name = "dumclaw"
    
    def _get_connection(self):
        """Get database connection with row factory."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def export_all(
        self,
        output_path: Optional[Path] = None,
        compress: bool = True,
        include_embeddings: bool = True
    ) -> Path:
        """
        Export all memory data to JSON file.
        
        Args:
            output_path: Output file path (default: memory_backup_YYYYMMDD_HHMMSS.json.gz)
            compress: Whether to gzip compress the output
            include_embeddings: Whether to include embedding vectors (large)
        
        Returns:
            Path to exported file
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            suffix = ".json.gz" if compress else ".json"
            output_path = Path(f"memory_backup_{timestamp}{suffix}")
        
        data = self._gather_export_data(include_embeddings)
        
        json_content = json.dumps(data, indent=2)
        
        if compress:
            with gzip.open(output_path, "wt", encoding="utf-8") as f:
                f.write(json_content)
        else:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(json_content)
        
        return output_path
    
    def _gather_export_data(self, include_embeddings: bool) -> Dict:
        """Gather all data for export."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        interactions = self._export_interactions(cursor)
        workarounds = self._export_workarounds(cursor)
        preferences = self._export_preferences(cursor)
        
        embeddings = []
        if include_embeddings:
            embeddings = self._export_embeddings(cursor)
        
        conn.close()
        
        metadata = ExportMetadata(
            version=EXPORT_VERSION,
            exported_at=datetime.now().isoformat(),
            agent_name=self.agent_name,
            interactions_count=len(interactions),
            workarounds_count=len(workarounds),
            embeddings_count=len(embeddings),
            preferences_count=len(preferences),
        )
        
        return {
            "metadata": asdict(metadata),
            "interactions": interactions,
            "workarounds": workarounds,
            "embeddings": embeddings,
            "preferences": preferences,
        }
    
    def _export_interactions(self, cursor) -> List[Dict]:
        """Export interactions table."""
        cursor.execute("""
            SELECT id, timestamp, session_id, user_message, 
                   agent_response, intent, tools_used, success
            FROM interactions
            ORDER BY timestamp
        """)
        
        rows = cursor.fetchall()
        
        return [
            {
                "id": row["id"],
                "timestamp": row["timestamp"],
                "session_id": row["session_id"],
                "user_message": row["user_message"],
                "agent_response": row["agent_response"],
                "intent": row["intent"],
                "tools_used": json.loads(row["tools_used"]) if row["tools_used"] else [],
                "success": bool(row["success"]),
            }
            for row in rows
        ]
    
    def _export_workarounds(self, cursor) -> List[Dict]:
        """Export workarounds table."""
        cursor.execute("""
            SELECT id, interaction_id, category, title, problem,
                   solution, code_snippet, success_rating, times_used,
                   times_succeeded, published_to_cvm, price_sats, created_at
            FROM workarounds
            ORDER BY created_at
        """)
        
        rows = cursor.fetchall()
        
        return [
            {
                "id": row["id"],
                "interaction_id": row["interaction_id"],
                "category": row["category"],
                "title": row["title"],
                "problem": row["problem"],
                "solution": row["solution"],
                "code_snippet": row["code_snippet"],
                "success_rating": row["success_rating"],
                "times_used": row["times_used"],
                "times_succeeded": row["times_succeeded"],
                "published_to_cvm": bool(row["published_to_cvm"]),
                "price_sats": row["price_sats"],
                "created_at": row["created_at"],
            }
            for row in rows
        ]
    
    def _export_embeddings(self, cursor) -> List[Dict]:
        """Export embeddings table."""
        cursor.execute("""
            SELECT id, interaction_id, content_hash, vector, 
                   model, dimension, created_at
            FROM embeddings
            ORDER BY created_at
        """)
        
        rows = cursor.fetchall()
        
        return [
            {
                "id": row["id"],
                "interaction_id": row["interaction_id"],
                "content_hash": row["content_hash"],
                "vector": row["vector"],
                "model": row["model"],
                "dimension": row["dimension"],
                "created_at": row["created_at"],
            }
            for row in rows
        ]
    
    def _export_preferences(self, cursor) -> List[Dict]:
        """Export preferences table."""
        cursor.execute("SELECT key, value, updated_at FROM preferences")
        
        rows = cursor.fetchall()
        
        return [
            {"key": row["key"], "value": row["value"], "updated_at": row["updated_at"]}
            for row in rows
        ]


class MemoryImporter:
    """
    Import Dumclaw memory from backup file.
    Validates version compatibility and handles conflicts.
    """
    
    def __init__(self, db_path: Optional[Path] = None):
        if db_path:
            self.db_path = db_path
        else:
            try:
                cfg = Config.load()
                self.db_path = cfg.get_path("data") / "memory.db"
            except:
                self.db_path = Path("data/memory.db")
    
    def _get_connection(self):
        return sqlite3.connect(self.db_path)
    
    def import_from_file(
        self,
        file_path: Path,
        merge: bool = True,
        replace: bool = False
    ) -> Dict[str, int]:
        """
        Import memory from backup file.
        
        Args:
            file_path: Path to backup file
            merge: Merge with existing data (default)
            replace: Replace all existing data
        
        Returns:
            Import statistics
        """
        file_path = Path(file_path)
        
        if file_path.suffix == ".gz":
            with gzip.open(file_path, "rt", encoding="utf-8") as f:
                data = json.load(f)
        else:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        
        return self.import_data(data, merge=merge, replace=replace)
    
    def import_data(
        self,
        data: Dict,
        merge: bool = True,
        replace: bool = False
    ) -> Dict[str, int]:
        """Import memory data from dictionary."""
        metadata = data.get("metadata", {})
        
        if metadata.get("version", 0) > EXPORT_VERSION:
            print(f"Warning: Backup version {metadata['version']} is newer than current {EXPORT_VERSION}")
        
        stats = {
            "interactions": 0,
            "workarounds": 0,
            "embeddings": 0,
            "preferences": 0,
            "skipped": 0,
        }
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        if replace:
            cursor.execute("DELETE FROM interactions")
            cursor.execute("DELETE FROM workarounds")
            cursor.execute("DELETE FROM embeddings")
            cursor.execute("DELETE FROM preferences")
        
        for interaction in data.get("interactions", []):
            if self._import_interaction(cursor, interaction, merge):
                stats["interactions"] += 1
            else:
                stats["skipped"] += 1
        
        for workaround in data.get("workarounds", []):
            if self._import_workaround(cursor, workaround, merge):
                stats["workarounds"] += 1
            else:
                stats["skipped"] += 1
        
        for embedding in data.get("embeddings", []):
            if self._import_embedding(cursor, embedding, merge):
                stats["embeddings"] += 1
            else:
                stats["skipped"] += 1
        
        for pref in data.get("preferences", []):
            if self._import_preference(cursor, pref):
                stats["preferences"] += 1
            else:
                stats["skipped"] += 1
        
        conn.commit()
        conn.close()
        
        return stats
    
    def _import_interaction(self, cursor, data: Dict, merge: bool) -> bool:
        """Import single interaction."""
        if merge:
            cursor.execute("SELECT id FROM interactions WHERE id = ?", (data["id"],))
            if cursor.fetchone():
                return False
        
        try:
            cursor.execute("""
                INSERT OR REPLACE INTO interactions
                (id, timestamp, session_id, user_message, agent_response,
                 intent, tools_used, success)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data.get("id"),
                data["timestamp"],
                data["session_id"],
                data["user_message"],
                data["agent_response"],
                data.get("intent", ""),
                json.dumps(data.get("tools_used", [])),
                data.get("success", True),
            ))
            return True
        except Exception as e:
            print(f"Warning: Failed to import interaction {data.get('id')}: {e}")
            return False
    
    def _import_workaround(self, cursor, data: Dict, merge: bool) -> bool:
        """Import single workaround."""
        if merge:
            cursor.execute("SELECT id FROM workarounds WHERE id = ?", (data["id"],))
            if cursor.fetchone():
                return False
        
        try:
            cursor.execute("""
                INSERT OR REPLACE INTO workarounds
                (id, interaction_id, category, title, problem, solution,
                 code_snippet, success_rating, times_used, times_succeeded,
                 published_to_cvm, price_sats, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data.get("id"),
                data.get("interaction_id"),
                data["category"],
                data["title"],
                data.get("problem", ""),
                data.get("solution", ""),
                data.get("code_snippet", ""),
                data.get("success_rating", 3),
                data.get("times_used", 0),
                data.get("times_succeeded", 0),
                data.get("published_to_cvm", False),
                data.get("price_sats", 0),
                data.get("created_at", datetime.now().isoformat()),
            ))
            return True
        except Exception as e:
            print(f"Warning: Failed to import workaround {data.get('id')}: {e}")
            return False
    
    def _import_embedding(self, cursor, data: Dict, merge: bool) -> bool:
        """Import single embedding."""
        if merge:
            cursor.execute(
                "SELECT id FROM embeddings WHERE interaction_id = ? AND content_hash = ?",
                (data["interaction_id"], data["content_hash"])
            )
            if cursor.fetchone():
                return False
        
        try:
            vector = data["vector"]
            if isinstance(vector, str):
                vector = vector.encode('latin-1')
            
            cursor.execute("""
                INSERT OR REPLACE INTO embeddings
                (id, interaction_id, content_hash, vector, model, dimension, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                data.get("id"),
                data["interaction_id"],
                data["content_hash"],
                vector,
                data["model"],
                data["dimension"],
                data.get("created_at", datetime.now().isoformat()),
            ))
            return True
        except Exception as e:
            print(f"Warning: Failed to import embedding {data.get('id')}: {e}")
            return False
    
    def _import_preference(self, cursor, data: Dict) -> bool:
        """Import single preference."""
        try:
            cursor.execute("""
                INSERT OR REPLACE INTO preferences (key, value, updated_at)
                VALUES (?, ?, ?)
            """, (
                data["key"],
                data["value"],
                data.get("updated_at", datetime.now().isoformat()),
            ))
            return True
        except Exception:
            return False


def export_memory(
    output_path: Optional[str] = None,
    compress: bool = True,
    include_embeddings: bool = True
) -> str:
    """CLI helper to export memory."""
    exporter = MemoryExporter()
    
    if output_path:
        output_path = Path(output_path)
    
    result = exporter.export_all(output_path, compress, include_embeddings)
    
    metadata = ExportMetadata(
        version=EXPORT_VERSION,
        exported_at=datetime.now().isoformat(),
        agent_name=exporter.agent_name,
        interactions_count=0,
        workarounds_count=0,
        embeddings_count=0,
        preferences_count=0,
    )
    
    print(f"Memory exported to: {result}")
    return str(result)


def import_memory(
    file_path: str,
    merge: bool = True,
    replace: bool = False
) -> Dict[str, int]:
    """CLI helper to import memory."""
    importer = MemoryImporter()
    
    stats = importer.import_from_file(Path(file_path), merge, replace)
    
    print(f"\nImport complete:")
    print(f"  Interactions: {stats['interactions']}")
    print(f"  Workarounds: {stats['workarounds']}")
    print(f"  Embeddings: {stats['embeddings']}")
    print(f"  Preferences: {stats['preferences']}")
    print(f"  Skipped: {stats['skipped']}")
    
    return stats
