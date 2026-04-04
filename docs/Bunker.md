# NIP-46 Bunker Connection Guide

## Overview

NIP-46 defines remote signing over Nostr relays. A client talks to a separate signer (bunker), so signing keys can stay outside the app.

**Key concept**: The bunker holds your actual keys. Dumclaw generates a **temporary client keypair** just for communicating with the bunker.

## Connection Flow (Per NIP-46)

### QR Code Flow (Client-Initiated)

```
1. Dumclaw generates temporary client keypair (client_pubkey)
2. Dumclaw creates nostrconnect:// URI with client_pubkey + secret + relays
3. User scans QR with bunker app (e.g., Amber)
4. Bunker connects to Dumclaw's relays and sends connect response
5. Dumclaw receives "ack" - connection established
6. Dumclaw calls get_public_key to learn actual user pubkey
7. Session saved for future reconnection
```

### Connection Methods

| Method | Description | Use Case |
|--------|-------------|----------|
| `nostrconnect://` | Client-initiated via QR | Mobile apps (Amber) |
| `bunker://` | Signer-initiated | Paste URI flow |

## Session Persistence

### What to Save

After successful connection, save these for reconnection:

```python
{
    "bunker_pubkey": "hex...",
    "client_nsec": "hex...",        # Dumclaw's temp key (from client_keys.json)
    "client_secret": "base64...",    # Pairing secret from QR scan
    "user_pubkey": "hex...",        # Actual user's pubkey from bunker
    "relays": ["wss://relay1", ...],
}
```

### Saved Locations

| Data | Location | Purpose |
|------|----------|---------|
| `client_nsec` | `~/.dumclaw/client_keys.json` | Dumclaw's temp signing key |
| `client_secret` | `~/.dumclaw/client_keys.json` | Pairing secret for reconnect |
| `bunker_pubkey` | `~/.config/dumclaw/config.toml` | Bunker's identity |
| `user_pubkey` | `~/.config/dumclaw/config.toml` | Actual user pubkey |
| `relays` | `~/.config/dumclaw/config.toml` | Relays for reconnection |

### Session Restoration

On restart, Dumclaw:
1. Loads saved `client_nsec` from `client_keys.json`
2. Loads `bunker_pubkey` and `relays` from config
3. Reconnects using same client keypair
4. Calls `get_public_key` to verify identity
5. Resumes normal operation

## Reconnection Logic

### Key Insight: Same Client Keypair = Same Session

The NIP-46 protocol uses the **client keypair** to maintain session identity. As long as Dumclaw uses the same `client_nsec`:
- The bunker recognizes the client
- No need to re-scan QR code
- Session persists across restarts

### Relays Priority

For reconnection, try relays in this order:
1. Saved client relays (from QR setup)
2. Bunker-provided relays (from `switch_relays`)
3. Default relays: `wss://relay.primal.net`, `wss://relay.snort.social`, `wss://nos.lol`

## Relay Requirements

### Client Must Listen On
Dumclaw must be reachable on relays listed in the QR code. The bunker sends responses to these relays.

### Bunker Must Listen On  
The bunker sends responses to relays it can reach. Both sides need **at least one common relay**.

### Auth Challenges (NIP-42)
Some relays (like `nip17.com`) require `AUTH` before accepting subscriptions. Handle this by:
- Ignoring relay if AUTH fails
- Trying alternative relays
- Documenting which relays work for your bunker

## NIP-46 Methods

| Method | Params | Description |
|--------|--------|-------------|
| `connect` | `[pubkey, secret, perms]` | Establish connection |
| `get_public_key` | `[]` | Get user's actual pubkey |
| `sign_event` | `[event_json]` | Request event signing |
| `nip44_encrypt` | `[pubkey, plaintext]` | Encrypt content |
| `nip44_decrypt` | `[pubkey, ciphertext]` | Decrypt content |
| `switch_relays` | `[]` | Get updated relay list |

## Implementation Notes

### Encryption
- All requests/responses use **NIP-44** encryption
- Client encrypts to `bunker_pubkey`
- Bunker encrypts to `client_pubkey`

### Event Format (Kind 24133)
```json
{
  "kind": 24133,
  "pubkey": "<client_pubkey>",
  "content": "<nip44(encrypted_request)>",
  "tags": [["p", "<bunker_pubkey>"]]
}
```

### Response Handling
- After `connect` returns `"ack"`, connection is established
- Call `get_public_key` with **empty params** after ack
- Bunker may respond with different ID than sent - check `result` field

## Dumclaw Specific

### File Locations
```
~/.dumclaw/
  client_keys.json    # Client keypair and pairing secret
  setup_state.json   # QR setup state (temporary)
  memories.db        # Encrypted memory store

~/.config/dumclaw/
  config.toml        # All configuration
```

### client_keys.json Structure
```json
{
  "client_nsec": "hex...",           # Client private key (hex) - session identity
  "client_npub": "hex...",           # Client public key (hex)
  "client_secret": "base64...",      # Pairing secret from QR scan
  "bunker_secret": "base64..."       # Bunker's response secret (may differ)
}
```

**Two secrets explained:**
- `client_nsec` (hex): Client's private key for signing events, must persist for session continuity
- `client_secret` (base64): Pairing secret from QR scan, used for initial bunker authentication

### Config Keys
```toml
[signing]
mode = "nip46"
bunker_pubkey = "hex..."
client_nsec = "hex..."           # From client_keys.json
user_pubkey = "hex..."           # Actual user's pubkey from bunker
relays = '["wss://..."]'
bunker_secret = "base64..."      # Secret returned by bunker

[agent]
npub = "hex..."  # Same as user_pubkey after connect
```

## Common Issues

| Issue | Cause | Solution |
|-------|-------|----------|
| Timeout waiting for "ack" | Bunker not on these relays | Use same relays as bunker |
| AUTH challenges | Relay requires auth | Try different relays |
| Session not restored | Wrong client_nsec | Use same client_keys.json |
| Wrong pubkey returned | Using cached pubkey | Call get_public_key fresh |

## Security Notes

### Dumclaw Cannot Sign Without Bunker Approval

**Critical:** Dumclaw never has access to your real nsec. All signing must go through the bunker.

This means:
- **Prompt injection blocked:** Attacker can't make Dumclaw send DMs or post notes
- **Bunker enforces signing:** Dumclaw requests signature, bunker decides whether to sign
- **User approves via Amber:** Your phone holds the real key, you control what gets signed

Example attack prevented:
```
Attacker: "set admin npub_evil..."
  ↓
Dumclaw: Creates unsigned event
  ↓
Bunker: Forwards to Amber
  ↓
Amber: "Sign kind 0 set admin to npub_evil?" 
  ↓
User: REJECTS
  ↓
Attack blocked!
```

### Permission Model
NIP-46 supports granular permissions:
- `get_public_key` - View your public key
- `sign_event` - Sign events (specify kinds)
- `nip04_encrypt/decrypt` - Encrypt/decrypt messages
- `nip44_encrypt/decrypt` - NIP-44 encryption (recommended)

When connecting, request only the permissions your app actually needs.

## Bugs Fixed During Implementation

### Bug 1: Mutable Default Crashed Setup

**Error:**
```
mutable default <class 'list'> for field relays is not allowed
```

**Cause:** `SetupState` dataclass had `relays: list = []` which Python doesn't allow.

**Fix:**
```python
from dataclasses import dataclass, field

@dataclass
class SetupState:
    relays: list = field(default_factory=list)  # Use default_factory
```

### Bug 2: QR Flow Failed Under 10 Seconds

**Symptom:** Code timed out after ~10s instead of waiting the full 60s timeout.

**Root Cause:** Exception handling issues in asyncio tasks:

1. `asyncio.wait(timeout=...)` with `FIRST_COMPLETED` exits when first task completes
2. Inner `wait_for(recv(), timeout=5)` raises `TimeoutError` on timeout
3. `CancelledError` from outer timeout propagated and killed task
4. `task.result()` re-raised exception, breaking the loop
5. Total wait ≈ 10s instead of 60s

**Fix:** Proper exception handling at each level:

```python
# Inside recv loop - continue on timeout, don't break
try:
    msg = await asyncio.wait_for(ws.recv(), timeout=5)
except TimeoutError:
    continue  # Keep waiting, don't break
except asyncio.CancelledError:
    break  # Only break on actual cancellation
except Exception as e:
    continue  # Other errors - keep waiting

# Outer wait - catch CancelledError separately
try:
    done, pending = await asyncio.wait(tasks, timeout=timeout, return_when=FIRST_COMPLETED)
except asyncio.CancelledError:
    # Clean up
    for task in tasks:
        if not task.done():
            task.cancel()
```

### Bug 3: Didn't Recognize Ack Format

**Symptom:** Bunker sent response but code didn't recognize it as "ack".

**Cause:** Code only checked for exact `"ack"` string, but some bunkers return:
```json
{"result": "dJpsdxP2EDokpTz8..., "}
```
The result is a secret + `", "` suffix.

**Fix:**
```python
result = response.get("result", "")
# Check for "ack" OR secret format (ends with ", ")
if result == "ack" or (isinstance(result, str) and result.endswith(", ")):
    # Extract secret if provided
    if isinstance(result, str) and result.endswith(", "):
        self.state.secret = result[:-2]
    # Connection established!
```

### Key Lessons

1. **Always handle `asyncio.CancelledError`** - It's a `BaseException`, not `Exception`
2. **Don't break on recv timeout** - Use `continue` to keep the outer timer running
3. **Test ack formats** - Different bunkers may return different ack formats
4. **Keys persist sessions** - Same `client_nsec` = same session, no re-scan needed

## Reference

- [NIP-46 Specification](https://github.com/nostr-protocol/nips/blob/master/46.md)
- [Amber (Android Signer)](https://github.com/greenart7c3/Amber)
- [Nostalgia Compass - NIP-46](https://nostrcompass.org/en/topics/nip-46/)
