# NIP-46 Remote Signer Implementation Plan

## Overview

Implement NIP-46 remote signing for Dumclaw using Amber (or any NIP-46 compatible wallet).

## Connection Methods

1. **URI Input** (Primary): User pastes existing `nostrconnect://` URI
2. **QR Code** (Fallback): Generate QR for new connections or troubleshooting

## Key Insight

The `nostrconnect://` URI **specifies which relays Amber must use**:
- User pastes URI → Amber connects using Dumclaw's preferred relays
- This gives Dumclaw control over relay infrastructure

## Default Configuration

### Relays
```python
DEFAULT_RELAYS = [
    "wss://relay.primal.net",
    "wss://relay.snort.social",
    "wss://nos.lol",
    "wss://relay.nostr.band",
]
```

### Permissions
```python
DEFAULT_PERMISSIONS = "get_public_key,sign_event:1,sign_event:4"
```

| Permission | Purpose |
|------------|---------|
| `get_public_key` | Retrieve user's npub |
| `sign_event:1` | Sign public notes |
| `sign_event:4` | Sign encrypted DMs |

## CLI Interface

```bash
# First-time setup (generates URI for QR display)
dumclaw remote-signer setup --relay wss://relay.primal.net

# Connect using existing URI
dumclaw remote-signer connect --uri "nostrconnect://..."

# Check status
dumclaw remote-signer status

# Show user's npub
dumclaw remote-signer whoami

# Reset connection
dumclaw remote-signer reset
```

## Connection State

File: `~/.config/dumclaw/nip46.json`

```json
{
  "version": 1,
  "client_sk": "hex...",
  "client_pk": "hex...",
  "user_pubkey": "hex...",
  "remote_pubkey": "hex...",
  "relays": ["wss://..."],
  "permissions": ["get_public_key", "sign_event:1", "sign_event:4"],
  "connected_at": "2026-03-25T12:00:00Z"
}
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    DUMCLAW AGENT                              │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─────────────────┐    ┌─────────────────┐               │
│  │  Runtime       │───▶│  Nip46Signer   │               │
│  │  (Gerald)      │    │                 │               │
│  └─────────────────┘    │  • sign_event()│               │
│                          │  • get_pubkey() │               │
│                          └────────┬────────┘               │
│                                   │                        │
│                                   ▼                        │
│                          ┌─────────────────┐               │
│                          │   NIP-46        │               │
│                          │   Protocol       │               │
│                          └────────┬────────┘               │
│                                   │                        │
│                                   ▼                        │
│                          ┌─────────────────┐               │
│                          │    Amber        │               │
│                          │   (Wallet)      │               │
│                          │                 │               │
│                          │  Shows request  │               │
│                          │  User approves  │               │
│                          └─────────────────┘               │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## File Structure

```
src/dumclaw/
├── network/
│   └── nip46.py              # Core NIP-46 client
│
tests/
├── test_nip46_permissions.py  # Test correct permissions
├── test_nip46_sign.py         # Test signing flow
├── test_nip46_persist.py      # Test persistence
└── test_nip46_reconnect.py     # Test reconnection
```

## Core Module API

```python
class Nip46Signer:
    """NIP-46 Remote Signer Client."""
    
    def __init__(
        self,
        relays: List[str] = DEFAULT_RELAYS,
        permissions: List[str] = DEFAULT_PERMISSIONS_LIST
    )
    
    # Connection
    def generate_connection_uri(self, name: str = "Dumclaw") -> str
    async def connect_uri(self, uri: str) -> str  # Returns user_pubkey
    async def reconnect(self) -> bool
    
    # Signing
    async def sign_event(self, event_data: dict) -> dict
    async def sign_text_note(self, content: str) -> dict
    async def sign_dm(self, recipient: str, content: str) -> dict
    
    # Utilities
    async def get_public_key(self) -> str
    def get_user_pubkey(self) -> str
    def is_connected(self) -> bool
    
    # Persistence
    def save(self, path: str)
    @classmethod
    def load(cls, path: str) -> "Nip46Signer"
```

## Reconnection Flow

```
┌─────────────────────────────────────────────────────────────┐
│                 RECONNECTION FLOW                            │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  On dumclaw start:                                          │
│  1. Load ~/.config/dumclaw/nip46.json                     │
│  2. Restore client keys                                    │
│  3. Attempt get_public_key() (validates connection)       │
│  4. If success → connected, ready to sign                │
│  5. If fails → prompt user to re-authorize              │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## Test Sequence

| Test | Description | Expected |
|------|-------------|----------|
| 1 | Connect with correct permissions | Ack received |
| 2 | Get public key | User npub returned |
| 3 | Sign kind:1 note | Approval prompt in Amber |
| 4 | Sign kind:4 DM | Approval prompt in Amber |
| 5 | Save/load state | Connection restored |
| 6 | Reconnect | Works without re-auth |

## Implementation Priority

1. **Phase 1**: Core client class with URI connect
2. **Phase 2**: Sign event methods (kind:1, kind:4)
3. **Phase 3**: State persistence
4. **Phase 4**: CLI integration
5. **Phase 5**: Reconnection logic

## Debug Notes

### Common Issues

| Issue | Cause | Fix |
|-------|-------|-----|
| sign_event times out | Missing `sign_event` permission | Include in connect params |
| kind:4 fails, kind:1 works | Missing `sign_event:4` permission | Use `sign_event:4` in perms |
| No ack on connect | Secret already used | Generate fresh secret |
| Response never received | Relay delivery issue | Try multiple relays |

### Permissions Format

```
"get_public_key,sign_event:1,sign_event:4"
```

Each permission separated by comma, no spaces.
