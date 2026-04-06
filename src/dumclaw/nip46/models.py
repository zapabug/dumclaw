"""
NIP-46 Data Models for Dumclaw.

Shared dataclasses used across all NIP-46 related code.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class NIP46Response:
    """Response from a NIP-46 request."""

    id: str
    result: str | None
    error: str | None


@dataclass
class ConnectionState:
    """State for an active NIP-46 connection."""

    bunker_pubkey: str = ""
    client_pubkey: str = ""
    client_sk: str = ""
    relays: list[str] = field(default_factory=list)
    secret: str = ""
    user_pubkey: str | None = None
    connected: bool = False

    def is_valid(self) -> bool:
        """Check if connection state has minimum required fields."""
        return bool(self.bunker_pubkey and self.client_pubkey and self.client_sk)


@dataclass
class ParsedBunkerURI:
    """Parsed components of a bunker URI."""

    pubkey: str
    relays: list[str] = field(default_factory=list)
    secret: str | None = None
    name: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ParsedBunkerURI":
        """Create from dictionary (e.g., from parse_uri)."""
        return cls(
            pubkey=data.get("pubkey", ""),
            relays=data.get("relays", []),
            secret=data.get("secret"),
            name=data.get("name"),
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "pubkey": self.pubkey,
            "relays": self.relays,
            "secret": self.secret,
            "name": self.name,
        }
