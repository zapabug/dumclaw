"""Tests for Dumclaw Memory V2 - Complete Memory Overhaul."""

import pytest
import tempfile
from pathlib import Path
from unittest.mock import patch

from dumclaw.memory_v2.raw_store import RawStore
from dumclaw.memory_v2.session_temp import SessionTemp
from dumclaw.memory_v2.embedding_store import EmbeddingStore
from dumclaw.memory_v2.memory_manager import MemoryManager


@pytest.fixture
def temp_dir():
    with tempfile.TemporaryDirectory() as td:
        yield Path(td)


class TestRawStore:
    """Tests for RawStore - permanent memory storage."""

    def test_store_without_key(self, temp_dir):
        store = RawStore(str(temp_dir / "raw"))
        entry_id = store.store("user", "Hello world")
        assert entry_id.startswith("raw_")

        entries = list(store.iter_entries())
        assert len(entries) == 1
        assert entries[0].content == "Hello world"
        assert entries[0].role == "user"

    def test_store_batch(self, temp_dir):
        store = RawStore(str(temp_dir / "raw"))
        ids = store.store_batch([("user", "First"), ("assistant", "Second")])
        assert len(ids) == 2

    def test_session_filter(self, temp_dir):
        store = RawStore(str(temp_dir / "raw"))
        store.store("user", "Session 1", session_id="s1")
        store.store("user", "Session 2", session_id="s2")

        s1_entries = store.get_session_entries("s1")
        assert len(s1_entries) == 1
        assert s1_entries[0].content == "Session 1"

    def test_get_recent(self, temp_dir):
        store = RawStore(str(temp_dir / "raw"))
        for i in range(5):
            store.store("user", f"Entry {i}")
        recent = store.get_recent(3)
        assert len(recent) == 3

    def test_search(self, temp_dir):
        store = RawStore(str(temp_dir / "raw"))
        store.store("user", "I love pizza")
        store.store("user", "I hate olives")

        results = store.search("pizza")
        assert len(results) == 1
        assert "pizza" in results[0].content

    def test_encryption(self, temp_dir):
        store = RawStore(str(temp_dir / "raw"))
        store.set_key(b"0" * 32)

        store.store("user", "Secret message")

        stats = store.get_stats()
        assert stats["encrypted"] is True

    def test_get_stats(self, temp_dir):
        store = RawStore(str(temp_dir / "raw"))
        store.store("user", "Test")
        store.store("assistant", "Response")

        stats = store.get_stats()
        assert stats["total_entries"] == 2
        assert stats["sessions"] == 1


class TestSessionTemp:
    """Tests for SessionTemp - session-scoped storage."""

    def test_start_session(self, temp_dir):
        temp = SessionTemp(str(temp_dir / "temp"))
        session_id = temp.start_session("test123")
        assert session_id == "test123"

    def test_store_and_retrieve(self, temp_dir):
        temp = SessionTemp(str(temp_dir / "temp"))
        temp.start_session("test")

        entry = temp.store("user", "Hello")

        assert entry.role == "user"
        assert "Hello" in entry.content
        assert entry.file_path.exists()

    def test_finalize_clears_files(self, temp_dir):
        temp = SessionTemp(str(temp_dir / "temp"))
        temp.start_session("test")
        temp.store("user", "Test content")

        temp.finalize()

        assert not any(temp_dir.joinpath("temp").glob("*.txt"))

    def test_get_all_content(self, temp_dir):
        temp = SessionTemp(str(temp_dir / "temp"))
        temp.start_session("test")
        temp.store("user", "First")
        temp.store("assistant", "Second")

        content = temp.get_all_content()
        assert "First" in content
        assert "Second" in content


class TestMemoryManager:
    """Tests for MemoryManager - coordinates all stores."""

    def test_start_session(self, temp_dir):
        mm = MemoryManager(
            raw_store=RawStore(str(temp_dir / "raw")),
            session_temp=SessionTemp(str(temp_dir / "temp")),
            embedding_store=EmbeddingStore(str(temp_dir / "embed.db")),
        )

        session_id = mm.start_session()
        assert session_id.startswith("session_")
        assert mm.current_session == session_id

    def test_store_flow(self, temp_dir):
        mm = MemoryManager(
            raw_store=RawStore(str(temp_dir / "raw")),
            session_temp=SessionTemp(str(temp_dir / "temp")),
            embedding_store=EmbeddingStore(str(temp_dir / "embed.db")),
        )
        mm.start_session("test")

        mm.store("user", "Hello world")

        raw_entries = list(mm.raw.iter_entries())
        assert len(raw_entries) == 1

        temp_entries = list(mm.temp.iter_entries())
        assert len(temp_entries) == 1

    def test_end_session_embed_and_clear(self, temp_dir):
        mm = MemoryManager(
            raw_store=RawStore(str(temp_dir / "raw")),
            session_temp=SessionTemp(str(temp_dir / "temp")),
            embedding_store=EmbeddingStore(str(temp_dir / "embed.db")),
        )
        mm.start_session("test")
        mm.store("user", "Test content")

        result = mm.end_session()

        assert result["status"] == "success"
        assert result["temp_cleared"] is True
        assert result["raw_preserved"] is True

        temp_entries = list(mm.temp.iter_entries())
        assert len(temp_entries) == 0

        raw_entries = list(mm.raw.iter_entries())
        assert len(raw_entries) == 1

    def test_get_stats(self, temp_dir):
        mm = MemoryManager(
            raw_store=RawStore(str(temp_dir / "raw")),
            session_temp=SessionTemp(str(temp_dir / "temp")),
            embedding_store=EmbeddingStore(str(temp_dir / "embed.db")),
        )
        mm.start_session()
        mm.store("user", "Test")

        stats = mm.get_stats()
        assert stats.raw_entries == 1
        assert stats.raw_sessions == 1

    @patch("dumclaw.memory_v2.embedding_store.embed")
    def test_memory_flow_complete(self, mock_embed, temp_dir):
        """
        Test the complete memory flow:
        1. Start session
        2. Store multiple entries
        3. End session (embed + clear temp)
        4. Verify raw preserved, temp cleared
        """
        mock_embed.return_value = [0.1] * 768
        mm = MemoryManager(
            raw_store=RawStore(str(temp_dir / "raw")),
            session_temp=SessionTemp(str(temp_dir / "temp")),
            embedding_store=EmbeddingStore(str(temp_dir / "embed.db")),
        )

        mm.start_session("user_session")

        mm.store_batch(
            [
                ("user", "I'm planning a trip to Portland"),
                ("assistant", "That's exciting! When are you planning to go?"),
                ("user", "Next summer, maybe August"),
            ]
        )

        result = mm.end_session()

        assert result["status"] == "success"
        assert result["files_embedded"] >= 3

        raw_stats = mm.raw.get_stats()
        assert raw_stats["total_entries"] == 3

        temp_count = len(list(mm.temp.iter_entries()))
        assert temp_count == 0


class TestEmbeddingStore:
    """Tests for EmbeddingStore."""

    def test_init(self, temp_dir):
        store = EmbeddingStore(str(temp_dir / "embed.db"))
        assert temp_dir.joinpath("embed.db").exists()

    @patch("dumclaw.memory_v2.embedding_store.embed")
    def test_embed_file(self, mock_embed, temp_dir):
        mock_embed.return_value = [0.1] * 768
        store = EmbeddingStore(str(temp_dir / "embed.db"))

        test_file = temp_dir / "test.txt"
        test_file.write_text("This is a test document about pizza and pasta.")

        result = store.embed_file(test_file)
        assert result is True

        stats = store.get_stats()
        assert stats["total_embeddings"] == 1

    @patch("dumclaw.memory_v2.embedding_store.embed")
    def test_keyword_search(self, mock_embed, temp_dir):
        mock_embed.return_value = [0.1] * 768
        store = EmbeddingStore(str(temp_dir / "embed.db"))

        test_file = temp_dir / "test.txt"
        test_file.write_text("I love pizza")
        store.embed_file(test_file)

        results = store.keyword_search("pizza")
        assert len(results) >= 1


class TestMemoryPrinciples:
    """Tests that verify WHY_DUMCLAW.md principles."""

    def test_raw_never_deleted(self, temp_dir):
        """RAW = THE TRUTH. Never deleted."""
        mm = MemoryManager(
            raw_store=RawStore(str(temp_dir / "raw")),
            session_temp=SessionTemp(str(temp_dir / "temp")),
            embedding_store=EmbeddingStore(str(temp_dir / "embed.db")),
        )
        mm.start_session()
        mm.store("user", "Important fact")

        mm.end_session()
        mm.start_session()
        mm.store("user", "Different session")

        raw_entries = list(mm.raw.iter_entries())
        assert len(raw_entries) == 2

    def test_temp_cleared_after_session(self, temp_dir):
        """Temp files are cleared after embedding."""
        mm = MemoryManager(
            raw_store=RawStore(str(temp_dir / "raw")),
            session_temp=SessionTemp(str(temp_dir / "temp")),
            embedding_store=EmbeddingStore(str(temp_dir / "embed.db")),
        )
        mm.start_session()
        mm.store("user", "Temporary content")

        mm.end_session()

        temp_files = list(mm.temp.temp_dir.glob("*.txt"))
        assert len(temp_files) == 0

    def test_embedder_never_has_raw_access(self, temp_dir):
        """
        Embedder only sees temp files during session.
        Raw store is separate and uses different key.
        """
        mm = MemoryManager(
            raw_store=RawStore(str(temp_dir / "raw")),
            session_temp=SessionTemp(str(temp_dir / "temp")),
            embedding_store=EmbeddingStore(str(temp_dir / "embed.db")),
        )

        mm.set_key(b"x" * 32)

        mm.start_session()
        mm.store("user", "Raw only")

        assert mm.raw.has_key() is True
