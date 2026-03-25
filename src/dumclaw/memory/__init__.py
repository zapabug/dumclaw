"""
Dumclaw Memory System
"""

from dumclaw.memory.database import MemoryDB, MemoryEntry
from dumclaw.memory.embedding import Embedder, get_embedder

# Legacy stubs for compatibility (to be implemented)
class Workaround:
    """Placeholder for workaround entries."""
    pass

def get_db():
    """Placeholder - returns a mock DB connection."""
    return None

__all__ = ["MemoryDB", "MemoryEntry", "Embedder", "get_embedder", "Workaround", "get_db"]
