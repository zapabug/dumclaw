import os
import pickle
from pathlib import Path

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
        self._encrypt(content)
        content_id = self.db.add_interaction(role, content)
        vector = embed(content)

        self.db.add_embedding(content_id, pickle.dumps(vector), "nomic-embed-text")

    async def retrieve(self, query: str) -> list[str]:
        rows = self.db.search(query)
        return [row["content"] for row in rows]

    async def search_memories(
        self, query: str, embedder=None, limit: int = 5
    ) -> list[tuple[dict, float]]:
        results = []
        rows = self.db.search(query, limit)
        for row in rows:
            memory = {
                "user": row["content"] if row["role"] == "user" else "",
                "assistant": row["content"] if row["role"] == "assistant" else "",
                "timestamp": row["timestamp"],
            }
            results.append((memory, 1.0))
        return results

    def get_stats(self) -> dict[str, int]:
        return self.db.get_stats()
