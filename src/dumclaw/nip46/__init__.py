"""
NIP-46 Module for Dumclaw.

Provides shared utilities and constants for NIP-46 remote signer connections.
"""

from dumclaw.nip46.constants import (
    CLIENT_KEYS_FILE,
    NIP46_DEFAULT_RELAYS,
    NIP46_KIND,
    NIP46_RELAYS,
    PERMISSIONS,
)
from dumclaw.nip46.models import ConnectionState, NIP46Response, ParsedBunkerURI
from dumclaw.nip46.utils import (
    decrypt_response,
    encrypt_request,
    get_default_relays,
    parse_uri,
    parse_uri_to_parsed,
    validate_hex_key,
)

__all__ = [
    "NIP46_KIND",
    "NIP46_RELAYS",
    "NIP46_DEFAULT_RELAYS",
    "PERMISSIONS",
    "CLIENT_KEYS_FILE",
    "NIP46Response",
    "ConnectionState",
    "ParsedBunkerURI",
    "parse_uri",
    "parse_uri_to_parsed",
    "encrypt_request",
    "decrypt_response",
    "get_default_relays",
    "validate_hex_key",
]
