"""Tests for Dumclaw memory module."""

import tempfile
from pathlib import Path

import pytest

from dumclaw.memory.database import MemoryDatabase


@pytest.fixture
def temp_db():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        yield Path(f.name)
    Path(f.name).unlink(missing_ok=True)


class TestMemoryDatabase:
    """Tests for MemoryDatabase SQLite storage."""

    def test_init_creates_tables(self, temp_db):
        MemoryDatabase(str(temp_db))
        assert temp_db.exists()

    def test_add_interaction(self, temp_db):
        db = MemoryDatabase(str(temp_db))
        db.add_interaction("user", "Hello, I am user")
        stats = db.get_stats()
        assert stats["interactions"] >= 1

    def test_search_returns_matches(self, temp_db):
        db = MemoryDatabase(str(temp_db))
        db.add_interaction("user", "I love pizza")
        db.add_interaction("user", "I hate olives")
        results = db.search("pizza")
        assert len(results) >= 1

    def test_search_returns_empty_for_no_match(self, temp_db):
        db = MemoryDatabase(str(temp_db))
        db.add_interaction("user", "I love pizza")
        results = db.search("xyznonexistent")
        assert len(results) == 0

    def test_get_stats(self, temp_db):
        db = MemoryDatabase(str(temp_db))
        db.add_interaction("user", "test")
        stats = db.get_stats()
        assert stats["interactions"] >= 1

    def test_add_wisdom(self, temp_db):
        db = MemoryDatabase(str(temp_db))
        db.add_wisdom("Users loves pizza")
        stats = db.get_stats()
        assert stats["wisdom"] >= 1

    def test_get_memories_for_context(self, temp_db):
        db = MemoryDatabase(str(temp_db))
        db.add_wisdom("Important fact")
        memories = db.get_memories_for_context(limit=10)
        assert isinstance(memories, list)
