"""
Dumclaw v2 - Encrypted Memory Storage
Stores memories with AES-256-GCM encryption.

Key management via NIP-46 bunker (preferred) or local file (fallback).
"""

import os
import json
import sqlite3
import struct
import base64
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional, Tuple

try:
    from Crypto.Cipher import AES
    from Crypto.Random import get_random_bytes
    HAS_CRYPTO = True
except ImportError:
    HAS_CRYPTO = False

DEFAULT_MEMORY_DIR = Path.home() / ".dumclaw" / "memories"


class EncryptedMemoryStore:
    """
    Encrypted memory storage for Dumclaw.
    
    Memory is encrypted at rest using AES-256-GCM.
    Encryption key is managed via NIP-46 bunker (preferred) 
    or local file (fallback).
    """
    
    def __init__(
        self, 
        memory_dir: str = None, 
        nip46_signer = None,
        key: bytes = None
    ):
        """
        Initialize encrypted memory store.
        
        Args:
            memory_dir: Directory for memory storage
            nip46_signer: NIP-46 signer for key management (preferred)
            key: Encryption key as bytes (for local fallback)
        """
        self.memory_dir = Path(memory_dir) if memory_dir else DEFAULT_MEMORY_DIR
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        
        self._nip46_signer = nip46_signer
        
        # Key state
        self._key: Optional[bytes] = key
        self._key_loaded: bool = key is not None
        
        # Initialize databases
        self._init_encrypted_db()
        self._init_index_db()
    
    async def _ensure_key(self):
        """Ensure we have the encryption key loaded."""
        if self._key_loaded:
            return
        
        if self._key is not None:
            self._key_loaded = True
            return
        
        if self._nip46_signer:
            try:
                key_b64 = await self._nip46_signer.get_encryption_key()
                self._key = base64.b64decode(key_b64)
                self._key_loaded = True
            except Exception:
                raise RuntimeError("Failed to get encryption key from bunker. Run setup first.")
        else:
            self._key = self._get_or_create_key_local()
            self._key_loaded = True
    
    def _get_or_create_key_local(self) -> bytes:
        """Get encryption key from local file or generate new one."""
        key_file = self.memory_dir / ".key"
        
        if key_file.exists():
            with open(key_file, "rb") as f:
                return f.read(32)
        
        key = get_random_bytes(32)
        key_file.write_bytes(key)
        key_file.chmod(0o600)
        return key
    
    async def setup_key_in_bunker(self):
        """Set up encryption key in bunker (first run only)."""
        if not self._nip46_signer:
            raise RuntimeError("No NIP-46 signer configured")
        
        try:
            await self._nip46_signer.get_encryption_key()
            return False  # Key already exists
        except:
            pass
        
        key_bytes = get_random_bytes(32)
        self._key = key_bytes
        self._key_loaded = True
        
        await self._nip46_signer.set_encryption_key(base64.b64encode(key_bytes).decode())
        return True  # Key was created
    
    async def has_key_in_bunker(self) -> bool:
        """Check if bunker has an encryption key."""
        if not self._nip46_signer:
            return False
        try:
            await self._nip46_signer.get_encryption_key()
            return True
        except:
            return False
    
    def _init_encrypted_db(self):
        """Initialize encrypted memory database."""
        conn = sqlite3.connect(str(self.memory_dir / "encrypted.db"))
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS encrypted_memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                iv BLOB NOT NULL,
                tag BLOB NOT NULL,
                encrypted_data BLOB NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        
        conn.commit()
        conn.close()
    
    def _init_index_db(self):
        """Initialize search index database (unencrypted)."""
        conn = sqlite3.connect(str(self.memory_dir / "index.db"))
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS memory_index (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                memory_id INTEGER NOT NULL,
                timestamp TEXT NOT NULL,
                search_terms TEXT,
                has_embedding INTEGER DEFAULT 0,
                FOREIGN KEY (memory_id) REFERENCES encrypted_memories(id)
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS embeddings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                memory_id INTEGER NOT NULL,
                vector BLOB NOT NULL,
                model TEXT,
                FOREIGN KEY (memory_id) REFERENCES encrypted_memories(id)
            )
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_timestamp 
            ON memory_index(timestamp)
        """)
        
        conn.commit()
        conn.close()
    
    def _encrypt_data(self, data: str, key: bytes) -> Tuple[bytes, bytes, bytes]:
        """Encrypt data using AES-256-GCM."""
        if not HAS_CRYPTO:
            raise RuntimeError("pycryptodome required for encrypted storage")
        
        iv = get_random_bytes(12)
        cipher = AES.new(key, AES.MODE_GCM, iv)
        encrypted_data, tag = cipher.encrypt_and_digest(data.encode('utf-8'))
        
        return iv, tag, encrypted_data
    
    def _decrypt_data(self, iv: bytes, tag: bytes, encrypted_data: bytes, key: bytes) -> str:
        """Decrypt data using AES-256-GCM."""
        if not HAS_CRYPTO:
            raise RuntimeError("pycryptodome required for encrypted storage")
        
        cipher = AES.new(key, AES.MODE_GCM, iv)
        decrypted_data = cipher.decrypt_and_verify(encrypted_data, tag)
        
        return decrypted_data.decode('utf-8')
    
    async def store_memory(
        self, 
        user_msg: str, 
        assistant_msg: str, 
        embedder=None, 
        search_terms: List[str] = None
    ) -> int:
        """Store an encrypted memory."""
        await self._ensure_key()
        
        memory_data = {
            "user": user_msg,
            "assistant": assistant_msg,
            "timestamp": datetime.now().isoformat()
        }
        
        iv, tag, encrypted = self._encrypt_data(json.dumps(memory_data), self._key)
        
        conn = sqlite3.connect(str(self.memory_dir / "encrypted.db"))
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO encrypted_memories (iv, tag, encrypted_data, created_at)
            VALUES (?, ?, ?, ?)
        """, (iv, tag, encrypted, datetime.now().isoformat()))
        
        memory_id = cursor.lastrowid
        
        embedding_id = None
        if embedder:
            try:
                combined = f"User: {user_msg}\nGerald: {assistant_msg}"
                vector = embedder.embed(combined)
                if vector:
                    vector_bytes = struct.pack(f"{len(vector)}f", *vector)
                    cursor.execute("""
                        INSERT INTO embeddings (memory_id, vector, model)
                        VALUES (?, ?, ?)
                    """, (memory_id, vector_bytes, "nomic-embed-text"))
                    embedding_id = cursor.lastrowid
            except Exception:
                pass
        
        conn.commit()
        conn.close()
        
        search_terms = search_terms or self._extract_search_terms(user_msg)
        
        index_conn = sqlite3.connect(str(self.memory_dir / "index.db"))
        index_conn.execute("""
            INSERT INTO memory_index (memory_id, timestamp, search_terms, has_embedding)
            VALUES (?, ?, ?, ?)
        """, (memory_id, datetime.now().isoformat(), 
              json.dumps(search_terms), 1 if embedding_id else 0))
        index_conn.commit()
        index_conn.close()
        
        return memory_id
    
    def _extract_search_terms(self, text: str) -> List[str]:
        """Extract search terms from text."""
        words = text.lower().split()
        stop_words = {'the', 'a', 'an', 'is', 'are', 'was', 'were', 'i', 'you', 
                      'we', 'they', 'to', 'of', 'in', 'for', 'on', 'with', 'that',
                      'this', 'it', 'be', 'have', 'has', 'had', 'my', 'your'}
        return [w for w in words if w not in stop_words and len(w) > 2]
    
    async def get_memory(self, memory_id: int) -> Optional[Dict]:
        """Retrieve and decrypt a specific memory."""
        await self._ensure_key()
        
        conn = sqlite3.connect(str(self.memory_dir / "encrypted.db"))
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT iv, tag, encrypted_data 
            FROM encrypted_memories 
            WHERE id = ?
        """, (memory_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return None
        
        iv, tag, encrypted = row
        return json.loads(self._decrypt_data(iv, tag, encrypted, self._key))
    
    async def search_memories(
        self, 
        query: str, 
        embedder=None, 
        limit: int = 3
    ) -> List[Tuple[Dict, float]]:
        """Search memories by semantic similarity or text match."""
        results = []
        
        if embedder:
            try:
                query_vector = embedder.embed(query)
                results = await self._search_by_vector(query_vector, limit)
            except Exception:
                results = []
        
        if not results:
            results = await self._search_by_text(query, limit)
        
        return results
    
    async def _search_by_vector(
        self, 
        query_vector: List[float], 
        limit: int
    ) -> List[Tuple[Dict, float]]:
        """Search using vector similarity."""
        await self._ensure_key()
        
        import math
        
        conn = sqlite3.connect(str(self.memory_dir / "index.db"))
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT e.memory_id, e.vector 
            FROM embeddings e
            JOIN memory_index i ON e.memory_id = i.memory_id
        """)
        
        rows = cursor.fetchall()
        conn.close()
        
        similarities = []
        for memory_id, vector_bytes in rows:
            vector_len = len(vector_bytes) // 4
            stored_vector = struct.unpack(f"{vector_len}f", vector_bytes)
            
            dot = sum(a * b for a, b in zip(query_vector, stored_vector))
            mag1 = math.sqrt(sum(a * a for a in query_vector))
            mag2 = math.sqrt(sum(a * a for a in stored_vector))
            
            if mag1 > 0 and mag2 > 0:
                similarity = dot / (mag1 * mag2)
                similarities.append((memory_id, similarity))
        
        similarities.sort(key=lambda x: x[1], reverse=True)
        
        results = []
        for memory_id, score in similarities[:limit]:
            memory = await self.get_memory(memory_id)
            if memory and score > 0.3:
                results.append((memory, score))
        
        return results
    
    async def _search_by_text(
        self, 
        query: str, 
        limit: int
    ) -> List[Tuple[Dict, float]]:
        """Search using indexed terms."""
        conn = sqlite3.connect(str(self.memory_dir / "index.db"))
        cursor = conn.cursor()
        
        query_terms = set(self._extract_search_terms(query))
        
        cursor.execute("""
            SELECT memory_id, search_terms, timestamp
            FROM memory_index
            ORDER BY timestamp DESC
            LIMIT ?
        """, (limit * 2,))
        
        rows = cursor.fetchall()
        conn.close()
        
        scored = []
        for memory_id, terms_json, _ in rows:
            terms = set(json.loads(terms_json))
            if terms:
                overlap = len(query_terms & terms)
                if overlap > 0:
                    score = overlap / len(query_terms | terms)
                    scored.append((memory_id, score))
        
        scored.sort(key=lambda x: x[1], reverse=True)
        
        results = []
        for memory_id, score in scored[:limit]:
            try:
                memory = await self.get_memory(memory_id)
                if memory:
                    results.append((memory, score))
            except:
                results.append(({"id": memory_id}, score))
        
        return results
    
    async def get_memories_for_context(
        self, 
        query: str, 
        embedder=None, 
        limit: int = 3
    ) -> str:
        """Get relevant memories formatted for LLM context."""
        results = await self.search_memories(query, embedder, limit)
        
        if not results:
            return ""
        
        memories = []
        for memory, score in results:
            if score > 0.3:
                memories.append(
                    f"[{memory.get('timestamp', '')[:10]}] "
                    f"You: {memory['user'][:150]}...\n"
                    f"  Gerald: {memory['assistant'][:150]}..."
                )
        
        return "\n\n---\n\n".join(memories)
