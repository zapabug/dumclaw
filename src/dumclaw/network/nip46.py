import json
from pathlib import Path

from ..llm.ollama import OllamaClient


class Nip46Signer:
    def __init__(self, keypair, bunker_uri: str):
        from .keys import NostrKeypair
        
        self._keypair: NostrKeypair = keypair
        self._bunker_uri = bunker_uri
        self._encryption_key: bytes | None = None
        self._remote_pubkey: str | None = None

    async def connect(self, llm_client: OllamaClient) -> str:
        prompt = f"Connect to bunker at {self._bunker_uri} using your keys. Return the connection URI."
        response = await llm_client.chat([{"role": "user", "content": prompt}])
        return f"{self._bunker_uri}?relay=wss://relay.example.com&pubkey={self._keypair.npub}"

    def get_public_key(self) -> str:
        return self._remote_pubkey or self._keypair.npub

    async def sign_event(self, event_json: str, llm_client: OllamaClient) -> str:
        prompt = f"Sign this event using the bunker connection: {event_json}"
        response = await llm_client.chat([{"role": "user", "content": prompt}])
        return response

    def get_encryption_key(self) -> bytes | None:
        return self._encryption_key

    def set_encryption_key(self, key: bytes) -> None:
        self._encryption_key = key

    def save(self, path: str) -> None:
        data = {
            "bunker_uri": self._bunker_uri,
            "remote_pubkey": self._remote_pubkey,
            "encryption_key": self._encryption_key.hex() if self._encryption_key else None,
        }
        Path(path).write_text(json.dumps(data))

    def load(self, path: str) -> None:
        data = json.loads(Path(path).read_text())
        self._bunker_uri = data["bunker_uri"]
        self._remote_pubkey = data["remote_pubkey"]
        if data.get("encryption_key"):
            self._encryption_key = bytes.fromhex(data["encryption_key"])
