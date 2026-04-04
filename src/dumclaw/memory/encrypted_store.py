import base64
import os
import pickle
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .database import MemoryDatabase
from .embedding import embed


class EncryptedMemoryStore:
    def __init__(
        self,
        db_path: str = ".dumclaw/memory.db",
        key_path: str = ".dumclaw/.key",
    ):
        self.db = MemoryDatabase(db_path)
        self.key_path = Path(key_path)
        self._key = self._load_or_generate_key()

    def _load_or_generate_key(self) -> bytes:
        if self.key_path.exists():
            return self.key_path.read_bytes()
        key = os.urandom(32)
        self.key_path.parent.mkdir(parents=True, exist_ok=True)
        self.key_path.write_bytes(key)
        self.key_path.chmod(0o600)
        return key

    def _encrypt(self, data: str) -> bytes:
        aesgcm = AESGCM(self._key)
        nonce = os.urandom(12)
        ciphertext = aesgcm.encrypt(nonce, data.encode(), None)
        return nonce + ciphertext

    def _decrypt(self, encrypted_data: bytes) -> str:
        aesgcm = AESGCM(self._key)
        nonce = encrypted_data[:12]
        ciphertext = encrypted_data[12:]
        return aesgcm.decrypt(nonce, ciphertext, None).decode()

    def set_key(self, key: bytes) -> None:
        self._key = key
        self.key_path.write_bytes(key)
        self.key_path.chmod(0o600)

    async def store(self, role: str, content: str) -> None:
        encrypted_content = self._encrypt(content)
        encrypted_b64 = base64.b64encode(encrypted_content).decode()
        content_id = self.db.add_interaction(role, encrypted_b64)
        vector = embed(content)
        self.db.add_embedding(content_id, pickle.dumps(vector), "nomic-embed-text")

    def retrieve_by_id(self, content_id: int) -> str | None:
        row = self.db.get_interaction(content_id)
        if row and row.get("content"):
            encrypted_bytes = base64.b64decode(row["content"])
            return self._decrypt(encrypted_bytes)
        return None

    async def search_memories(
        self, query: str, limit: int = 5
    ) -> list[tuple[dict[str, Any], float]]:
        results = []
        rows = self.db.search_by_embedding(query, limit)
        for row in rows:
            encrypted_content = row.get("content", "")
            if encrypted_content:
                try:
                    decrypted = self._decrypt(base64.b64decode(encrypted_content))
                except Exception:
                    decrypted = "[decryption failed]"
            else:
                decrypted = ""
            memory = {
                "user": decrypted if row["role"] == "user" else "",
                "assistant": decrypted if row["role"] == "assistant" else "",
                "timestamp": row["timestamp"],
            }
            results.append((memory, 1.0))
        return results

    def get_stats(self) -> dict[str, int]:
        return self.db.get_stats()
