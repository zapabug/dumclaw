"""
Raw Store - Permanent Memory Storage

RAW = User input + LLM output = THE TRUTH
- Stored permanently
- Never deleted
- Never modified
- Source of truth for everything
"""

from __future__ import annotations

import base64
import json
import os
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class RawStats(TypedDict):
    total_entries: int
    sessions: int
    encrypted: bool


@dataclass
class RawEntry:
    id: str
    role: str
    content: str
    timestamp: float
    session_id: str


class RawStore:
    """Permanent raw memory storage. NEVER DELETED."""

    def __init__(self, data_dir: str = ".dumclaw/memories"):
        self.data_dir = Path(data_dir)
        self.raw_dir = self.data_dir / "raw"
        self._index_file = self.data_dir / "raw_index.jsonl"
        self._key: bytes | None = None
        self._setup()

    def _setup(self) -> None:
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        if not self._index_file.exists():
            self._index_file.write_text("")

    def set_key(self, key: bytes) -> None:
        """Set encryption key. Key should be derived from user's passphrase."""
        self._key = key

    def has_key(self) -> bool:
        return self._key is not None

    def _encrypt(self, data: str) -> bytes:
        if not self._key:
            raise ValueError("Encryption key not set")
        aesgcm = AESGCM(self._key)
        nonce = os.urandom(12)
        ciphertext = aesgcm.encrypt(nonce, data.encode(), None)
        return nonce + ciphertext

    def _decrypt(self, encrypted_data: bytes) -> str:
        if not self._key:
            raise ValueError("Decryption key not set")
        aesgcm = AESGCM(self._key)
        nonce = encrypted_data[:12]
        ciphertext = encrypted_data[12:]
        return aesgcm.decrypt(nonce, ciphertext, None).decode()

    def store(
        self,
        role: str,
        content: str,
        session_id: str = "default",
    ) -> str:
        """Store raw data. NEVER DELETED. Returns entry ID."""
        entry_id = f"raw_{int(time.time() * 1000)}"

        entry = {
            "id": entry_id,
            "role": role,
            "session_id": session_id,
            "timestamp": time.time(),
        }

        if self._key:
            encrypted_content = self._encrypt(content)
            entry["content"] = base64.b64encode(encrypted_content).decode()
            entry["encrypted"] = True
        else:
            entry["content"] = content
            entry["encrypted"] = False

        with open(self._index_file, "a") as f:
            f.write(json.dumps(entry) + "\n")

        return entry_id

    def store_batch(
        self,
        entries: list[tuple[str, str]],
        session_id: str = "default",
    ) -> list[str]:
        """Store multiple entries. Returns list of entry IDs."""
        ids = []
        with open(self._index_file, "a") as f:
            for role, content in entries:
                entry_id = f"raw_{int(time.time() * 1000)}"
                entry = {
                    "id": entry_id,
                    "role": role,
                    "session_id": session_id,
                    "timestamp": time.time(),
                }
                if self._key:
                    encrypted_content = self._encrypt(content)
                    entry["content"] = base64.b64encode(encrypted_content).decode()
                    entry["encrypted"] = True
                else:
                    entry["content"] = content
                    entry["encrypted"] = False
                f.write(json.dumps(entry) + "\n")
                ids.append(entry_id)
        return ids

    def iter_entries(self) -> Iterator[RawEntry]:
        """Iterate all entries. Yields decrypted entries."""
        if not self._index_file.exists():
            return

        for line in self._index_file.read_text().splitlines():
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
                if entry.get("encrypted") and self._key:
                    content = self._decrypt(base64.b64decode(entry["content"]))
                else:
                    content = entry["content"]
                yield RawEntry(
                    id=entry["id"],
                    role=entry["role"],
                    content=content,
                    timestamp=entry["timestamp"],
                    session_id=entry.get("session_id", "default"),
                )
            except Exception:
                continue

    def get_session_entries(self, session_id: str) -> list[RawEntry]:
        """Get all entries for a session."""
        return [e for e in self.iter_entries() if e.session_id == session_id]

    def get_recent(self, limit: int = 100) -> list[RawEntry]:
        """Get most recent entries."""
        entries = list(self.iter_entries())
        entries.sort(key=lambda e: e.timestamp, reverse=True)
        return entries[:limit]

    def search(self, query: str, limit: int = 10) -> list[RawEntry]:
        """Simple keyword search in raw content."""
        results = []
        query_lower = query.lower()
        for entry in self.iter_entries():
            if query_lower in entry.content.lower():
                results.append(entry)
                if len(results) >= limit:
                    break
        return results

    def get_stats(self) -> RawStats:
        """Get storage statistics."""
        total = 0
        sessions = set()
        for entry in self.iter_entries():
            total += 1
            sessions.add(entry.session_id)
        return {
            "total_entries": total,
            "sessions": len(sessions),
            "encrypted": self._key is not None,
        }


_raw_store: RawStore | None = None


def get_raw_store(data_dir: str = ".dumclaw/memories") -> RawStore:
    global _raw_store
    if _raw_store is None:
        _raw_store = RawStore(data_dir)
    return _raw_store
