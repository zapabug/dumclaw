# NIP-46 Bunker Connection - Complete Reference

## Overview

NIP-46 defines remote signing over Nostr relays. A **client** app talks to a **signer/bunker**, so signing keys stay on the user's device.

**Reference Implementations:**
- [Amber (Android)](https://github.com/greenart7c3/Amber) - Primary reference
- [nostr-tools v2](https://github.com/nbd-wtf/nostr-tools) - TypeScript/JavaScript
- [NIP-46 Spec](https://github.com/nostr-protocol/nips/blob/master/46.md)

---

## Dumclaw Uses Option 2: Independent Random Keys

Dumclaw generates independent ephemeral client keys for both paste and QR flows.

```python
# Generate ephemeral client keys
client = Keys.generate()
client_sk = client.secret_key()  # SAVE for persistence!
client_pk = client.public_key().to_hex()
```

**Why Option 2:**
- QR flow requires generating ephemeral keys anyway
- Consistent approach for both paste and QR flows
- Standard NIP-46 approach

---

## Two Flows Supported

### Flow 1: Paste (`bunker://`) - Bunker → Dumclaw

User pastes `bunker://` URI into Dumclaw.

```
bunker://<bunker_pubkey>?relay=<url>&secret=<secret>
```

### Flow 2: QR (`nostrconnect://`) - Dumclaw → Bunker

Dumclaw generates `nostrconnect://` URI, bunker scans it.

```
nostrconnect://<client_pubkey>?relay=<url>&relay=<url>&secret=<secret>&name=<app_name>
```

---

## URI Formats

### Signer-Initiated (`bunker://`) - Paste Flow

```
bunker://<bunker_pubkey>?relay=<url>&relay=<url>&secret=<secret>
```

**Example:**
```
bunker://699af55b12ba03620cda782766ea5555b78f2b94ff36f1855c69cd4126f3b545?relay=wss://relay.primal.net&relay=wss://relay.nip46.com&secret=e7dd81be-fa32-47ea-8a7d-32230aa5ffba
```

### Client-Initiated (`nostrconnect://`) - QR Code Flow

```
nostrconnect://<client_pubkey>?relay=<url>&relay=<url>&secret=<secret>&name=<app_name>
```

---

## Dumclaw Wizard - What to Save

### Required Configuration

```toml
[signing]
mode = "nip46"

# Client keys (ephemeral, generated)
client_sk = "hex_private_key"
client_pk = "hex_public_key"

# Bunker identification (paste flow) OR discovered after connect (QR flow)
bunker_pubkey = "hex_pubkey"

# Relays
nip46_relays = '["wss://relay.primal.net", "wss://relay.nip46.com"]'
```

### Optional

```toml
# Secret from URI - only needed for initial connect
# Can be discarded after receiving ack
bunker_secret = "uuid-secret"
```

### Retrieved After Connect

```toml
# User's actual Nostr identity (via get_public_key)
user_pubkey = "npub1..." or "hex..."
```

---

## Paste Flow (bunker://)

1. User pastes `bunker://` URI
2. Dumclaw generates ephemeral client keys
3. Dumclaw sends connect TO bunker
4. Bunker responds with ack
5. Connection established

### Code Example (Paste Flow)

```python
async def paste_flow(bunker_uri):
    # Parse URI
    bunker_pubkey, relays, secret = parse_uri(bunker_uri)
    
    # Generate ephemeral client keys
    client = Keys.generate()
    client_sk = client.secret_key()
    client_pk = client.public_key().to_hex()
    
    # Build connect request
    req = {
        "id": "conn_1",
        "method": "connect",
        "params": [client_pk, secret, "get_public_key,sign_event,nip44_encrypt,nip44_decrypt"]
    }
    
    # Encrypt to bunker
    encrypted = nip44_encrypt(client_sk, PublicKey.parse(bunker_pubkey), json.dumps(req), Nip44Version.V2)
    
    # Build event with p-tag
    builder = EventBuilder(Kind(24133), encrypted)
    builder = builder.tags([Tag.parse(["p", bunker_pubkey])])
    event = builder.build(client.public_key()).sign_with_keys(client)
    
    # Send via WebSocket
    # Subscribe, send event, wait for response
    
    # Save: client_sk, bunker_pubkey, relays
```

---

## QR Flow (`nostrconnect://`)

1. Dumclaw generates ephemeral client keys
2. Dumclaw creates `nostrconnect://` URI
3. User shows URI/QR to bunker
4. Bunker scans, connects TO dumclaw
5. Dumclaw receives connect request
6. Dumclaw sends ACK
7. Connection established

### Code Example (QR Flow)

```python
async def qr_flow():
    # Generate ephemeral client keys
    client = Keys.generate()
    client_sk = client.secret_key()
    client_pk = client.public_key().to_hex()
    
    # Create URI for bunker to scan
    relays = ["wss://relay.nip46.com", "wss://relay.primal.net"]
    relay_params = "&".join([f"relay={r}" for r in relays])
    uri = f"nostrconnect://{client_pk}?{relay_params}&secret=connect&name=Dumclaw"
    
    # Display URI/QR to user
    print(uri)
    
    # Subscribe to events tagged with our client key
    # Wait for bunker's connect request
    
    # When receive connect request:
    # 1. Extract bunker_pubkey from event.pubkey
    # 2. Decrypt with client_sk + bunker_pubkey
    # 3. Validate secret in params
    # 4. Send ACK response
    
    # After ACK:
    # Send get_public_key → get user's npub
    
    # Save: client_sk, bunker_pubkey, relays
```

### QR Flow Key Difference

**Bunker initiates connection!** Bunker sends connect TO dumclaw.

```
Bunker → sends kind 24133 event TO dumclaw
         - event.pubkey = bunker's pubkey
         - tags = [["p", client_pubkey]]
         - content = NIP-44 encrypted connect request
```

Dumclaw must:
1. Subscribe to events tagged with client_pubkey
2. Decrypt incoming events using `client_sk + bunker_pubkey`
3. Reply with ACK

---

## Encryption Patterns

### Parameters
```python
nip44_encrypt(secret_key, recipient_pubkey, plaintext, Nip44Version.V2)
nip44_decrypt(secret_key, sender_pubkey, ciphertext)
```

### Encryption Target
- **Client encrypts TO bunker** using `client_sk + bunker_pubkey`
- **Bunker encrypts TO client** using `bunker_privkey + client_pubkey`

### Decryption
```python
# Decrypt bunker's response
decrypted = nip44_decrypt(
    client_sk,           # Client's secret key
    bunker_pubkey,      # Bunker's public key (from URI or event)
    response_content
)
```

---

## Method Reference

### connect
Establishes connection. First method to call.

**Request params:** `[client_pubkey, secret, permissions]`
```json
{
  "method": "connect",
  "params": ["client_pubkey", "secret", "get_public_key,sign_event,nip44_encrypt,nip44_decrypt"]
}
```

**Response:** `{"result": "ack"}`

### get_public_key
Gets user's actual pubkey from bunker.

**Request params:** `[]`

**Response:** `{"result": "<user_pubkey_hex>"}`

### sign_event
Requests event signing.

**Request params:** `[event_json_string]`
```json
{
  "method": "sign_event",
  "params": ["{\"kind\":1,\"content\":\"Hello\",\"tags\":[],\"created_at\":123456}"]
}
```

**Response:** `{"result": "{\"id\":\"...\",\"sig\":\"...\",...}"}`

---

## Recommended Relays for NIP-46

### Dedicated NIP-46 Relays (Best)
| Relay | Notes |
|-------|-------|
| `wss://relay.nip46.com` | Public NIP-46 relay |
| `wss://bucket.coracle.social` | Community recommended |
| `wss://relay.nsec.app` | nsec.app official |

### General Nostr Relays (May Work)
| Relay | Notes |
|-------|-------|
| `wss://relay.primal.net` | Popular, works for NIP-46 |
| `wss://relay.damus.io` | Damus relay |

---

## Common Issues & Debugging

### Issue: "invalid secret"

**Possible causes:**
1. Secret already used (expired)
2. Secret format wrong
3. Client key mismatch

**Fix:** Generate fresh URI

### Issue: "already connected"

**Cause:** Bunker already has a stored connection for this client pubkey.

**Fix:** Generate fresh URI with new secret

---

## Permission Flow - Two Gates

### Gate 1: Connect with Permissions

The **third parameter** in connect is CRITICAL - it requests permissions from the bunker.

```python
# Connect request with permissions (Gate 1)
req = {
    "id": "conn_1",
    "method": "connect",
    "params": [
        client_pk,           # Client's pubkey
        secret,              # Secret from URI
        "get_public_key,sign_event,nip44_encrypt,nip44_decrypt"  # PERMISSIONS
    ]
}
```

**Response:** `{"result": "ack"}` - This only means bunker received the request, NOT that permissions were granted!

### Gate 2: Individual Actions

Each action (sign_event, get_public_key, etc.) triggers its own permission check:

| Action | Triggers | User Response |
|--------|----------|---------------|
| sign_event | Permission prompt | Approve/Deny |
| get_public_key | Permission prompt | Approve/Deny (often auto-approved) |
| nip44_encrypt | Permission prompt | Approve/Deny |
| nip44_decrypt | Permission prompt | Approve/Deny |

---

## Session Model

### What is a Session?

A session is established when the **secret** from the wizard (QR or paste) is used to connect. Once connected with a valid secret, the session is **always running** until:
1. Secret changes (user generates new one)
2. User removes all permissions from Amber

### Session Persistence

```python
# Session is stored in config
signing.bunker_secret = "d0d29cca5a56408168a015cc2c14efc0"  # Secret from wizard

# Once connected, ALL subsequent requests use this session
# No need to "re-establish" - just connect and use
```

---

## Understanding Responses

### "ack" is NOT approval

```
{"result": "ack"}
```
This ONLY means "bunker received your request". It does NOT mean permissions were granted or user approved.

### Permission Granted
```json
{"id": "sign_123", "result": "{\"id\":\"abc...\",\"sig\":\"def...\",...}"}
```
- Has `result` with signed event data

### Permission Denied
```json
{"id": "sign_123", "result": "", "error": "user rejected"}
```
- Has `error` with "user rejected"

### Timeout
```json
{"id": "sign_123", "result": null, "error": "Timeout"}
```
- No response after ~30 seconds

---

## Working Test Snippets

### Test: Single sign_event with ID matching

```python
import asyncio
import json
import time
import websockets
from nostr_sdk import Keys, EventBuilder, Kind, nip44_encrypt, nip44_decrypt, Nip44Version, PublicKey, Tag

NIP46_KIND = 24133

async def test_sign_event(client, bunker_pubkey, secret, relays):
    client_pk = client.public_key().to_hex()
    client_sk = client.secret_key()

    # 1. Connect with permissions (Gate 1)
    connect_req = {
        "id": f"conn_{int(time.time() * 1000)}",
        "method": "connect",
        "params": [client_pk, secret, "get_public_key,sign_event,nip44_encrypt,nip44_decrypt"],
    }

    # ... send connect, wait for ack ...

    # 2. Send sign_event (Gate 2) - THIS triggers approve/deny
    event_data = {
        "kind": 0,
        "content": json.dumps({"name": "Test"}),
        "created_at": int(time.time()),
        "tags": [],
    }

    sign_req = {
        "id": f"sign_{int(time.time() * 1000)}",
        "method": "sign_event",
        "params": [json.dumps(event_data)],
    }
    
    sign_request_id = sign_req["id"]  # Track this specific ID

    # ... send sign_event ...

    # 3. Wait for response - MUST match request ID to avoid stale messages
    for _ in range(60):
        msg = await ws.recv()
        data = json.loads(msg)
        if data[0] == "EVENT" and data[2]["pubkey"] == bunker_pubkey:
            dec = nip44_decrypt(client_sk, PublicKey.parse(bunker_pubkey), data[2]["content"])
            resp = json.loads(dec)
            
            # CRITICAL: Only accept if ID matches
            if resp.get("id") != sign_request_id:
                continue  # Ignore stale messages
            
            if resp.get("result"):
                return "approved"  # User approved
            if resp.get("error"):
                return "denied"    # User denied

    return "timeout"
```

### Key Points in Test Code

1. **Track request ID**: Store the sign_req["id"] before sending
2. **Match response ID**: Only accept responses where response["id"] == request_id
3. **Ignore stale**: Responses from previous requests have different IDs
4. **Wait for decision**: Loop up to 60 seconds for approve/deny

---

## Auth Modes and Skills

| Mode | Description | Bunker | Skills |
|------|-------------|--------|--------|
| No Nostr | Not connected to Nostr | N/A | None |
| Bot Keys | User provides their nsec | No | post_note, send_dm, reply_dm (direct) |
| New Bot Keys | Dumclaw generates keys | No | post_note, send_dm, reply_dm (direct) |
| Bunker (NIP-46) | Via Amber | Yes | All + Gate 2 approval |

### Skills with Gate 2 (Bunker only)

| Skill | Metadata | Notes |
|-------|----------|-------|
| post_note | Content of note | Public - user sees what will be posted |
| send_dm | Recipient + message | Private - user sees who it's going to |
| set_admin | Target npub | Admin change - approve/deny |
| allow_npub | Target npub | Allow list change - approve/deny |

### Skills without Gate 2

| Skill | Notes |
|-------|-------|
| reply_dm | Default Nostr chat - no extra approval needed |
| memory_* | Local-only, no NIP-46 involved |

---

## Error Handling

When permission is denied, return specific errors:

```python
# Permission denied by user
if not signed_event:
    return SkillResult(
        success=False,
        message="Permission denied. Could not sign event. Please try again.",
        error="permission_denied",
    )
```

| Error Type | Message | Cause |
|------------|---------|-------|
| permission_denied | "Permission denied" | User rejected |
| connection_failed | "Could not connect" | Bunker unreachable |
| timeout | "Request timed out" | No response after 30s |

---

## Configuration Values

```toml
[signing]
mode = "nip46"
bunker_pubkey = "cbc901159dd38ba8bcd1fccaa0c5ab907b8b5dcb1511751ac467583de0e41d63"
bunker_secret = "d0d29cca5a56408168a015cc2c14efc0"  # Secret from wizard
client_nsec = "dae158fed5e298a6e4792296875636fe1a75960f3481dcdc8cfa91e30ec29a9b"
nip46_relays = [
    "wss://relay.nip46.com",
    "wss://relay.primal.net",
    "wss://relay.snort.social",
]
```

---

    #Dumclaw requirements
    
1. **Option 2** - Dumclaw generates independent ephemeral keys
2. **Save client_sk** - For persistent connections
3. **Save bunker_pubkey** - Discovered from URI or event.pubkey
4. **Two flows** - Paste (bunker→Dumclaw) and QR (Dumclaw→bunker)
5. **QR flow** - Bunker initiates, dumclaw receives and replies
6. **Permanent Connection** - Bunker keeps connection until deleted
7. **Reconnection** - Load saved keys, send requests
8. **Gate 1** - Connect with third param for permissions
9. **Gate 2** - Individual actions trigger approve/deny prompts
10. **Session** - Established by secret, persists until secret changes or permissions removed
11. **ID Matching** - Always match response ID to request ID to avoid stale messages
