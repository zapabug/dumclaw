"""
NIP-46 Utility Functions for Dumclaw.

Shared utilities for parsing URIs and encrypting/decrypting NIP-46 messages.
"""

import json
from typing import Any

from dumclaw.nip46.constants import NIP46_DEFAULT_RELAYS
from dumclaw.nip46.models import ParsedBunkerURI

try:
    from nostr_sdk import (
        Nip44Version,
        PublicKey,
        SecretKey,
        nip44_decrypt,
        nip44_encrypt,
    )

    NOSTR_SDK_AVAILABLE = True
except ImportError:
    NOSTR_SDK_AVAILABLE = False


def parse_uri(uri: str) -> dict[str, Any] | None:
    """
    Parse a bunker URI into components.

    Supports formats:
    - bunker://<pubkey>?relay=<url>&relay=<url>
    - nostrconnect://<pubkey>?relay=<url>&secret=<secret>&name=<name>

    Returns:
        dict with keys: pubkey, relays, secret (optional), name (optional)
        None if parsing fails
    """
    if not NOSTR_SDK_AVAILABLE:
        return None

    try:
        if uri.startswith("bunker://"):
            uri = uri[9:]
        elif uri.startswith("nostrconnect://"):
            uri = uri[14:]
        else:
            return None

        if "?" not in uri:
            return {"pubkey": uri, "relays": [], "secret": None, "name": None}

        pubkey_part, query_part = uri.split("?", 1)
        pubkey = pubkey_part.strip("/")

        params: dict[str, Any] = {"relays": []}
        for pair in query_part.split("&"):
            if "=" in pair:
                key, value = pair.split("=", 1)
                key = key.strip()
                value = value.strip()

                if key == "relay":
                    relays_list = params.get("relays", [])
                    if not isinstance(relays_list, list):
                        relays_list = []
                    relays_list.append(value)
                    params["relays"] = relays_list
                elif key in ("secret", "name"):
                    params[key] = value

        return {
            "pubkey": pubkey,
            "relays": params.get("relays", []),
            "secret": params.get("secret"),
            "name": params.get("name"),
        }
    except Exception:
        return None


def parse_uri_to_parsed(uri: str) -> ParsedBunkerURI | None:
    """Parse a bunker URI and return a ParsedBunkerURI object."""
    data = parse_uri(uri)
    if data:
        return ParsedBunkerURI.from_dict(data)
    return None


def encrypt_request(
    client_sk: str | SecretKey,
    bunker_pubkey: str,
    request_data: dict[str, Any],
    version: Nip44Version = Nip44Version.V2,
) -> str:
    """
    Encrypt a NIP-46 request for sending to bunker.

    Args:
        client_sk: Client secret key (hex or SecretKey object)
        bunker_pubkey: Bunker public key (hex)
        request_data: Request dict with id, method, params
        version: NIP-44 version to use

    Returns:
        Encrypted content string
    """
    if not NOSTR_SDK_AVAILABLE:
        raise RuntimeError("nostr-sdk not installed")

    if isinstance(client_sk, str):
        sk = SecretKey.from_hex(client_sk)
    else:
        sk = client_sk

    bunker_pk = PublicKey.parse(bunker_pubkey)
    content = json.dumps(request_data)
    return nip44_encrypt(sk, bunker_pk, content, version)


def decrypt_response(
    client_sk: str | SecretKey,
    sender_pubkey: str,
    encrypted_content: str,
) -> dict[str, Any]:
    """
    Decrypt a NIP-46 response from bunker.

    Args:
        client_sk: Client secret key (hex or SecretKey object)
        sender_pubkey: Sender's public key (hex)
        encrypted_content: Encrypted content from event

    Returns:
        Decrypted response dict
    """
    if not NOSTR_SDK_AVAILABLE:
        raise RuntimeError("nostr-sdk not installed")

    if isinstance(client_sk, str):
        sk = SecretKey.from_hex(client_sk)
    else:
        sk = client_sk

    sender_pk = PublicKey.parse(sender_pubkey)
    decrypted = nip44_decrypt(sk, sender_pk, encrypted_content)
    return dict[str, Any](json.loads(decrypted))


def get_default_relays() -> list[str]:
    """Get default relays for NIP-46 connections."""
    return NIP46_DEFAULT_RELAYS.copy()


def validate_hex_key(key: str, length: int = 64) -> bool:
    """Validate that a string is a valid hex key."""
    if not key or len(key) != length:
        return False
    return all(c in "0123456789abcdef" for c in key.lower())
