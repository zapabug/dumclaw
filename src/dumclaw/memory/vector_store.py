"""
Dumclaw v2 - Vector Store
Similarity search using stored embeddings
"""

import math
import sqlite3
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple
from dataclasses import dataclass

from dumclaw.config import Config
from dumclaw.memory.embedding import EmbeddingPipeline

@dataclass
class SearchResult:
    interaction_id: int
    similarity: float
    user_message: str
    agent_response: str
    timestamp: str
    intent: str

class VectorStore:
    """
    Vector similarity search for memory recall.
    Uses cosine similarity to find relevant past interactions.
    """
    
    def __init__(
        self,
        embedding_pipeline: Optional[EmbeddingPipeline] = None,
        db_path: Optional[Path] = None
    ):
        self.pipeline = embedding_pipeline or EmbeddingPipeline()
        
        if db_path:
            self.db_path = db_path
        else:
            try:
                cfg = Config.load()
                self.db_path = cfg.get_path("data") / "memory.db"
            except:
                self.db_path = Path("data/memory.db")
    
    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        """Compute cosine similarity between two vectors."""
        if len(a) != len(b):
            return 0.0
        
        dot_product = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        
        if norm_a == 0 or norm_b == 0:
            return 0.0
        
        return dot_product / (norm_a * norm_b)
    
    def _euclidean_distance(self, a: List[float], b: List[float]) -> float:
        """Compute Euclidean distance between two vectors."""
        if len(a) != len(b):
            return float('inf')
        
        return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))
    
    def _load_all_embeddings(self) -> List[Tuple[int, List[float]]]:
        """Load all embeddings from database."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT e.id, e.interaction_id, e.vector, e.dimension
            FROM embeddings e
            INNER JOIN interactions i ON e.interaction_id = i.id
        """)
        
        rows = cursor.fetchall()
        conn.close()
        
        embeddings = []
        for row in rows:
            vector = self.pipeline.blob_to_vector(row["vector"], row["dimension"])
            embeddings.append((row["interaction_id"], vector))
        
        return embeddings
    
    def search(
        self,
        query: str,
        top_k: int = 5,
        min_similarity: float = 0.0,
        session_filter: Optional[str] = None
    ) -> List[SearchResult]:
        """
        Search for similar interactions based on query text.
        
        Args:
            query: Text to search for
            top_k: Number of results to return
            min_similarity: Minimum similarity threshold (0-1)
            session_filter: Optional session ID to filter results
        
        Returns:
            List of SearchResult sorted by similarity
        """
        query_vector = self.pipeline.embed_text(query)
        if not query_vector:
            return []
        
        embeddings = self._load_all_embeddings()
        if not embeddings:
            return []
        
        results = []
        
        for interaction_id, vector in embeddings:
            similarity = self._cosine_similarity(query_vector, vector)
            
            if similarity >= min_similarity:
                results.append((interaction_id, similarity))
        
        results.sort(key=lambda x: x[1], reverse=True)
        results = results[:top_k]
        
        if not results:
            return []
        
        interaction_ids = [r[0] for r in results]
        placeholders = ",".join("?" * len(interaction_ids))
        
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        query_sql = f"""
            SELECT id, user_message, agent_response, timestamp, intent
            FROM interactions
            WHERE id IN ({placeholders})
        """
        
        if session_filter:
            query_sql += " AND session_id = ?"
            cursor.execute(query_sql, interaction_ids + [session_filter])
        else:
            cursor.execute(query_sql, interaction_ids)
        
        rows = cursor.fetchall()
        conn.close()
        
        row_map = {row["id"]: row for row in rows}
        
        search_results = []
        for interaction_id, similarity in results:
            if interaction_id in row_map:
                row = row_map[interaction_id]
                search_results.append(SearchResult(
                    interaction_id=interaction_id,
                    similarity=round(similarity, 4),
                    user_message=row["user_message"],
                    agent_response=row["agent_response"],
                    timestamp=row["timestamp"],
                    intent=row["intent"] or "",
                ))
        
        return search_results
    
    def search_by_vector(
        self,
        query_vector: List[float],
        top_k: int = 5,
        min_similarity: float = 0.0
    ) -> List[Tuple[int, float]]:
        """Search using an already-computed vector."""
        embeddings = self._load_all_embeddings()
        
        if not embeddings:
            return []
        
        results = []
        for interaction_id, vector in embeddings:
            similarity = self._cosine_similarity(query_vector, vector)
            if similarity >= min_similarity:
                results.append((interaction_id, similarity))
        
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]
    
    def find_similar_conversations(
        self,
        topic: str,
        max_results: int = 3
    ) -> List[Dict[str, Any]]:
        """Find entire conversations similar to a topic."""
        results = self.search(topic, top_k=max_results)
        
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        conversations = []
        for result in results:
            cursor.execute("""
                SELECT session_id FROM interactions WHERE id = ?
            """, (result.interaction_id,))
            row = cursor.fetchone()
            
            if row:
                session_id = row["session_id"]
                
                cursor.execute("""
                    SELECT user_message, agent_response, timestamp, intent
                    FROM interactions
                    WHERE session_id = ?
                    ORDER BY timestamp
                """, (session_id,))
                
                messages = cursor.fetchall()
                
                conversations.append({
                    "session_id": session_id,
                    "similarity": result.similarity,
                    "message_count": len(messages),
                    "messages": [
                        {
                            "user": m["user_message"],
                            "agent": m["agent_response"],
                            "timestamp": m["timestamp"],
                            "intent": m["intent"],
                        }
                        for m in messages
                    ],
                })
        
        conn.close()
        return conversations
    
    def get_recent_context(
        self,
        current_session: str,
        current_message: str,
        lookback: int = 5
    ) -> str:
        """
        Build context string from recent similar interactions.
        Useful for providing context to the LLM.
        """
        similar = self.search(
            current_message,
            top_k=lookback,
            session_filter=current_session
        )
        
        if not similar:
            return ""
        
        context_parts = ["Relevant past interactions:"]
        
        for i, result in enumerate(similar, 1):
            context_parts.append(f"\n{i}. [{result.timestamp}]")
            context_parts.append(f"   You said: {result.user_message[:100]}...")
            context_parts.append(f"   I responded: {result.agent_response[:100]}...")
        
        return "\n".join(context_parts)
    
    def get_cluster_summary(self, min_similarity: float = 0.7) -> List[Dict]:
        """
        Identify clusters of similar interactions.
        Returns representative topics from the memory.
        """
        embeddings = self._load_all_embeddings()
        
        if len(embeddings) < 2:
            return []
        
        clusters = []
        used = set()
        
        for i, (inter_id, vec) in enumerate(embeddings):
            if inter_id in used:
                continue
            
            cluster_members = [(inter_id, 1.0)]
            used.add(inter_id)
            
            for j, (other_id, other_vec) in enumerate(embeddings):
                if other_id in used:
                    continue
                
                sim = self._cosine_similarity(vec, other_vec)
                if sim >= min_similarity:
                    cluster_members.append((other_id, sim))
                    used.add(other_id)
            
            if len(cluster_members) >= 2:
                cluster_ids = [m[0] for m in cluster_members]
                
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                placeholders = ",".join("?" * len(cluster_ids))
                cursor.execute(f"""
                    SELECT user_message FROM interactions
                    WHERE id IN ({placeholders})
                    ORDER BY timestamp DESC
                    LIMIT 3
                """, cluster_ids)
                
                sample_messages = [row[0] for row in cursor.fetchall()]
                conn.close()
                
                clusters.append({
                    "size": len(cluster_members),
                    "representative": sample_messages[0][:50] if sample_messages else "Unknown",
                    "sample_topics": [m[:30] for m in sample_messages[:3]],
                    "interaction_ids": cluster_ids,
                })
        
        clusters.sort(key=lambda x: x["size"], reverse=True)
        return clusters[:10]
