from nostr_sdk import Keys, NostrAddress

from .nip46 import Nip46Signer


class NostrKeypair:
    def __init__(self, keys: Keys):
        self._keys = keys

    @classmethod
    def generate(cls) -> "NostrKeypair":
        keys = Keys.generate()
        return cls(keys)

    @classmethod
    def from_nsec(cls, nsec: str) -> "NostrKeypair":
        keys = Keys.parse(nsec)
        return cls(keys)

    @property
    def npub(self) -> str:
        return self._keys.public_key().to_hex()

    @property
    def nsec(self) -> str:
        return self._keys.secret_key_hex()

    def get_public_key(self) -> str:
        return self.npub

    def get_signer(self, bunker_uri: str | None = None) -> Nip46Signer | None:
        if bunker_uri:
            return Nip46Signer(self, bunker_uri)
        return None

    def save(self, path: str) -> None:
        with open(path, "w") as f:
            f.write(self.nsec)

    @classmethod
    def load(cls, path: str) -> "NostrKeypair":
        with open(path, "r") as f:
            nsec = f.read().strip()
        return cls.from_nsec(nsec)
