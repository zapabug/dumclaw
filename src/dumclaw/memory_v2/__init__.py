"""
Dumclaw Memory Module - Complete Overhaul

Memory Model:
- Raw data = FOREVER (permanent, never deleted)
- Temp files = Session-scoped (unencrypted, cleared after embedding)
- Embeddings = Derived (can be regenerated from raw)
- Embedder = Session-scoped (NEVER has persistent keys)

Based on WHY_DUMCLAW.md and DELTA patterns.
"""

from .embedding_store import EmbeddingStore, get_embedding_store
from .memory_manager import MemoryManager, get_memory_manager
from .raw_store import RawStore, get_raw_store
from .session_temp import SessionTemp, get_session_temp

__all__ = [
    "RawStore",
    "get_raw_store",
    "SessionTemp",
    "get_session_temp",
    "EmbeddingStore",
    "get_embedding_store",
    "MemoryManager",
    "get_memory_manager",
]
