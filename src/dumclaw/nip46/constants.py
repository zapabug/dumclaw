"""
NIP-46 Constants for Dumclaw.

Shared constants used across all NIP-46 related code.
"""

NIP46_KIND = 24133

NIP46_RELAYS = [
    "wss://relay.nip46.com",
    "wss://relay.primal.net",
    "wss://relay.damus.io",
]

NIP46_DEFAULT_RELAYS = [
    "wss://relay.nip46.com",
    "wss://relay.primal.net",
    "wss://relay.snort.social",
]

PERMISSIONS = "get_public_key,sign_event,nip44_encrypt,nip44_decrypt"

CLIENT_KEYS_FILE = "~/.dumclaw/client_keys.json"
