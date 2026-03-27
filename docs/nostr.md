# Nostr Integration

Dumclaw v2 uses `nostr-sdk` for proper event signing and relay communication.

## Architecture

```
┌─────────────┐         NIP-46          ┌─────────────┐
│    Bot      │◄────────────────────────►│ User Wallet │
│  (no sk)   │   sign_request / approve  │   (has sk)  │
└─────────────┘                          └─────────────┘
      │                                         │
      │ nostr-sdk Client                        │
      ▼                                         │
┌─────────────────────────────────────────────────┐
│                     Relays                      │
│  wss://relay.dumstr.net                        │
│  wss://relay.snort.social                     │
│  wss://nos.lol                                │
│  wss://relay.nostr.band                       │
└─────────────────────────────────────────────────┘
```

## Signing Modes

### Bot Keys (Default)
Bot generates and manages its own `nsec`. Signing is automatic.

```toml
[signing]
mode = "bot_keys"
```

### NIP-46 Remote Signer
Bot has no private key. All signing requests go to user's wallet for approval.

```toml
[signing]
mode = "nip46"
nip46_uri = "nostrconnect://..."
```

## Event Types

| Kind | Type | Description |
|------|------|-------------|
| 1 | Text Note | Public messages |
| 4 | Encrypted DM | Private messages (NIP-44 encryption) |
| 1059 | Gift Wrap | NIP-17 anonymous messages |
| 24133 | NIP-46 Request | Signature request |
| 24134 | NIP-46 Response | Signature response |

## Encryption

DMs use **NIP-44** encryption (NIP-04 is deprecated).

```python
# Encryption flow
encrypted = nip44_encrypt(sender_sk, recipient_pubkey, content, Nip44Version.V2)
```

## Multi-Relay Publishing

Events are published to multiple relays for redundancy:

```python
DEFAULT_RELAYS = [
    "wss://relay.dumstr.net",
    "wss://relay.snort.social", 
    "wss://nos.lol",
    "wss://relay.nostr.band",
]
```

## Usage

```python
from dumclaw.network.nostr_client import NostrClient, SigningMode

# Initialize
client = NostrClient(signing_mode=SigningMode.BOT_KEYS)
npub, nsec = client.generate_keys()

# Send text note
event = await client.create_text_note("Hello Nostr!")
await client.publish(event)

# Send DM
dm = await client.create_dm("npub1...", "Secret message")
await client.publish(dm)
```

## Dependencies

- `nostr-sdk` - Rust-based Nostr library for proper signing
