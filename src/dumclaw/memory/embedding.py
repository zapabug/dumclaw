"""
Dumclaw v2 - Embedding Pipeline
Handles text embedding creation via Ollama
"""

import hashlib
import json
import sqlite3
import struct
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple
from dataclasses import dataclass
from datetime import datetime

from dumclaw.llm import OllamaClient, EmbeddingRequest
from dumclaw.config import Config

@dataclass
class EmbeddingResult:
    id: Optional[int]
    interaction_id: int
    content_hash: str
    vector: List[float]
    model: str
    dimension: int
    created_at: datetime

class EmbeddingCache:
    """LRU cache for embeddings to avoid re-computation."""
    
    def __init__(self, max_size: int = 1000):
        self.max_size = max_size
        self.cache: Dict[str, List[float]] = {}
        self.access_order: List[str] = []
    
    def get(self, key: str) -> Optional[List[float]]:
        if key in self.cache:
            self.access_order.remove(key)
            self.access_order.append(key)
            return self.cache[key]
        return None
    
    def put(self, key: str, value: List[float]):
        if key in self.cache:
            self.access_order.remove(key)
        elif len(self.cache) >= self.max_size:
            oldest = self.access_order.pop(0)
            del self.cache[oldest]
        
        self.cache[key] = value
        self.access_order.append(key)
    
    def clear(self):
        self.cache.clear()
        self.access_order.clear()

class EmbeddingPipeline:
    """
    Handles embedding creation and management for the memory system.
    Integrates with Ollama's embedding API.
    """
    
    def __init__(
        self,
        ollama_client: Optional[OllamaClient] = None,
        model: Optional[str] = None,
        cache_size: int = 1000
    ):
        self.client = ollama_client or OllamaClient()
        self.embedding_model = model or self._detect_embedding_model()
        self.cache = EmbeddingCache(max_size=cache_size)
        self.db_path = self._get_db_path()
        self._init_db()
    
    def _detect_embedding_model(self) -> Optional[str]:
        """Auto-detect available embedding model."""
        return self.client.detect_embedding_model()
    
    def _get_db_path(self) -> Path:
        """Get path to embeddings database."""
        try:
            cfg = Config.load()
            return cfg.get_path("data") / "memory.db"
        except:
            return Path("data/memory.db")
    
    def _init_db(self):
        """Initialize embeddings table if not exists."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS embeddings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                interaction_id INTEGER REFERENCES interactions(id),
                content_hash TEXT NOT NULL,
                vector BLOB NOT NULL,
                model TEXT NOT NULL,
                dimension INTEGER NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(interaction_id, content_hash)
            )
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_content_hash ON embeddings(content_hash)
        """)
        
        conn.commit()
        conn.close()
    
    def compute_hash(self, text: str) -> str:
        """Compute SHA-256 hash of text."""
        return hashlib.sha256(text.encode()).hexdigest()
    
    def vector_to_blob(self, vector: List[float]) -> bytes:
        """Serialize vector to bytes for storage."""
        return struct.pack(f"{len(vector)}f", *vector)
    
    def blob_to_vector(self, blob: bytes, dimension: int) -> List[float]:
        """Deserialize bytes back to vector."""
        return list(struct.unpack(f"{dimension}f", blob))
    
    def embed_text(self, text: str, use_cache: bool = True) -> Optional[List[float]]:
        """Create embedding for a single text."""
        if not self.embedding_model:
            print("Warning: No embedding model available")
            return None
        
        content_hash = self.compute_hash(text)
        
        if use_cache:
            cached = self.cache.get(content_hash)
            if cached:
                return cached
        
        try:
            request = EmbeddingRequest(model=self.embedding_model, text=text)
            response = self.client.create_embedding(request)
            
            self.cache.put(content_hash, response.embedding)
            return response.embedding
        except Exception as e:
            print(f"Error creating embedding: {e}")
            return None
    
    def embed_batch(self, texts: List[str]) -> List[Optional[List[float]]]:
        """Create embeddings for multiple texts."""
        results = []
        for text in texts:
            embedding = self.embed_text(text)
            results.append(embedding)
        return results
    
    def store_embedding(
        self,
        interaction_id: int,
        text: str,
        vector: List[float]
    ) -> Optional[int]:
        """Store embedding in database."""
        if not vector:
            return None
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        content_hash = self.compute_hash(text)
        vector_blob = self.vector_to_blob(vector)
        
        try:
            cursor.execute("""
                INSERT INTO embeddings 
                (interaction_id, content_hash, vector, model, dimension)
                VALUES (?, ?, ?, ?, ?)
            """, (
                interaction_id,
                content_hash,
                vector_blob,
                self.embedding_model,
                len(vector)
            ))
            
            embedding_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            return embedding_id
        except sqlite3.IntegrityError:
            conn.close()
            return None
    
    def get_embedding(self, interaction_id: int) -> Optional[Tuple[List[float], int]]:
        """Retrieve embedding vector for an interaction."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT vector, dimension FROM embeddings
            WHERE interaction_id = ?
            LIMIT 1
        """, (interaction_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            vector_blob, dimension = row
            return self.blob_to_vector(vector_blob, dimension)
        return None
    
    def embed_and_store(self, interaction_id: int, text: str) -> Optional[List[float]]:
        """Create and store embedding for text."""
        vector = self.embed_text(text)
        if vector:
            self.store_embedding(interaction_id, text, vector)
        return vector
    
    def get_embedding_stats(self) -> Dict[str, Any]:
        """Get embedding statistics."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*), AVG(dimension) FROM embeddings")
        count_row = cursor.fetchone()
        
        cursor.execute("SELECT dimension FROM embeddings LIMIT 1")
        dim_row = cursor.fetchone()
        
        conn.close()
        
        return {
            "total_embeddings": count_row[0] if count_row else 0,
            "average_dimension": round(count_row[1], 1) if count_row and count_row[1] else 0,
            "embedding_model": self.embedding_model,
            "model_available": self.embedding_model is not None,
            "cache_size": len(self.cache.cache),
            "cache_max": self.cache.max_size,
        }
    
    def reindex_all(self, batch_size: int = 50) -> Dict[str, int]:
        """Re-embed all interactions without embeddings."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT i.id, i.user_message, i.agent_response
            FROM interactions i
            LEFT JOIN embeddings e ON i.id = e.interaction_id
            WHERE e.id IS NULL
            ORDER BY i.id
        """)
        
        missing = cursor.fetchall()
        
        stats = {
            "total": len(missing),
            "success": 0,
            "failed": 0,
        }
        
        for i, row in enumerate(missing):
            text = f"{row['user_message']} {row['agent_response']}"
            vector = self.embed_text(text)
            
            if vector:
                self.store_embedding(row["id"], text, vector)
                stats["success"] += 1
            else:
                stats["failed"] += 1
            
            if (i + 1) % batch_size == 0:
                print(f"  Progress: {i + 1}/{len(missing)}")
        
        conn.close()
        return stats
    
    def clear_cache(self):
        """Clear the embedding cache."""
        self.cache.clear()
    
    def export_embeddings(self, limit: Optional[int] = None) -> List[Dict]:
        """Export embeddings for backup."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        query = "SELECT * FROM embeddings"
        if limit:
            query += f" LIMIT {limit}"
        
        cursor.execute(query)
        rows = cursor.fetchall()
        conn.close()
        
        exports = []
        for row in rows:
            vector = self.blob_to_vector(row["vector"], row["dimension"])
            exports.append({
                "id": row["id"],
                "interaction_id": row["interaction_id"],
                "content_hash": row["content_hash"],
                "vector": vector,
                "model": row["model"],
                "dimension": row["dimension"],
                "created_at": row["created_at"],
            })
        
        return exports
    
    def import_embeddings(self, embeddings: List[Dict]) -> int:
        """Import embeddings from backup."""
        imported = 0
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        for emb in embeddings:
            vector_blob = self.vector_to_blob(emb["vector"])
            
            try:
                cursor.execute("""
                    INSERT OR REPLACE INTO embeddings
                    (id, interaction_id, content_hash, vector, model, dimension, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    emb.get("id"),
                    emb["interaction_id"],
                    emb["content_hash"],
                    vector_blob,
                    emb["model"],
                    emb["dimension"],
                    emb.get("created_at", datetime.now().isoformat()),
                ))
                imported += 1
            except Exception as e:
                print(f"Warning: Failed to import embedding {emb.get('id')}: {e}")
        
        conn.commit()
        conn.close()
        
        return imported


def get_pipeline() -> EmbeddingPipeline:
    """Get default embedding pipeline instance."""
    return EmbeddingPipeline()
