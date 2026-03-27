"""
Dumclaw v2 - Memory System

Memories are encrypted at rest using AES-256-GCM.
"""

from dumclaw.memory.database import MemoryDB, MemoryEntry
from dumclaw.memory.embedding import Embedder, get_embedder
from dumclaw.memory.encrypted_store import EncryptedMemoryStore

__all__ = [
    "MemoryDB",
    "MemoryEntry", 
    "Embedder",
    "get_embedder",
    "EncryptedMemoryStore",
]
