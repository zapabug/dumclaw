"""
Dumclaw tools - Functions the LLM can call via native tool calling.

Tools provide capabilities to the LLM through the tool calling interface.
Memories are encrypted - only relevant context is returned.
"""

import asyncio
from typing import Optional

_memory_store = None


def get_memory_store():
    """Get or create the encrypted memory store."""
    global _memory_store
    if _memory_store is None:
        from dumclaw.memory.encrypted_store import EncryptedMemoryStore
        _memory_store = EncryptedMemoryStore()
    return _memory_store


def get_embedder():
    """Get the embedder for memory search."""
    try:
        from dumclaw.memory.embedding import get_embedder
        return get_embedder()
    except Exception:
        return None


def get_memory_tool() -> dict:
    """Get the memory search tool definition for Ollama."""
    return {
        "type": "function",
        "function": {
            "name": "memory_search",
            "description": "Search your memories for relevant context. Use this when the user asks about something you've discussed before, asks you to 'remember' something, or references a past conversation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "What to search for in memories. Be specific - include names, places, or topics mentioned."
                    }
                },
                "required": ["query"]
            }
        }
    }


def memory_search(query: str) -> str:
    """Search Gerald's memories for relevant context."""
    try:
        store = get_memory_store()
        embedder = get_embedder()
        
        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(
                store.get_memories_for_context(query, embedder=embedder, limit=3)
            )
        finally:
            loop.close()
        
        return result
    except Exception as e:
        try:
            from dumclaw.memory.database import MemoryDB
            db = MemoryDB()
            return db.get_memories_for_context(query, limit=3)
        except Exception:
            return f"Memory search unavailable: {e}"


def get_all_tools() -> list:
    """Get all available tools for the LLM."""
    return [get_memory_tool()]


def execute_tool(tool_name: str, arguments: dict) -> str:
    """Execute a tool by name with given arguments."""
    if tool_name == "memory_search":
        return memory_search(**arguments)
    else:
        return f"Unknown tool: {tool_name}"


async def store_memory_async(user_msg: str, assistant_msg: str) -> int:
    """Store a conversation pair in encrypted memory (async)."""
    store = get_memory_store()
    embedder = get_embedder()
    return await store.store_memory(user_msg, assistant_msg, embedder=embedder)


def store_memory(user_msg: str, assistant_msg: str) -> int:
    """Store a conversation pair in encrypted memory."""
    try:
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(store_memory_async(user_msg, assistant_msg))
        finally:
            loop.close()
    except Exception as e:
        try:
            from dumclaw.memory.database import MemoryDB
            db = MemoryDB()
            return db.add_conversation_pair(user_msg, assistant_msg)
        except Exception:
            return -1
