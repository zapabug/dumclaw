# NIP-46 Bunker Connection - Complete Reference

## Overview

NIP-46 defines remote signing over Nostr relays. A **client** app talks to a **signer/bunker**, so signing keys stay on the user's device.

**Reference Implementations:**
- [Amber (Android)](https://github.com/greenart7c3/Amber) - Primary reference
- [nostr-tools v2](https://github.com/nbd-wtf/nostr-tools) - TypeScript/JavaScript
- [NIP-46 Spec](https://github.com/nostr-protocol/nips/blob/master/46.md)

---

## URI Formats

### Client-Initiated (`nostrconnect://`) - QR Code Flow

```
nostrconnect://<client_pubkey>?relay=<url>&relay=<url>&secret=<secret>&name=<app_name>&perms=<permissions>
```

**Example:**
```
nostrconnect://a1b2c3d4e5f6...?relay=wss://relay.primal.net&secret=abc123&name=Dumclaw
```

**Parsing (from Amber):**
```python
data = uri.replace("nostrconnect://", "")
parts = data.split("?")
pubkey = parts[0]  # BEFORE the ?
params = dict(p.split("=", 1) for p in parts[1].split("&"))
# params["secret"], params["relay"], params["name"]
```

### Signer-Initiated (`bunker://`) - Paste Flow

```
bunker://<bunker_pubkey>?relay=<url>&relay=<url>&secret=<secret>
```

**Example:**
```
bunker://699af55b12ba03620cda782766ea5555b78f2b94ff36f1855c69cd4126f3b545?relay=wss://relay.primal.net&relay=wss://relay.nip46.com&secret=e7dd81be-fa32-47ea-8a7d-32230aa5ffba
```

**Key points:**
- `bunker_pubkey` is the bunker's actual pubkey (not the client's)
- `secret` is a UUID-style shared secret for this connection
- Each connection gets a fresh secret - old secrets give "already connected" error

**Parsing:**
```python
def parse_bunker_uri(uri):
    if uri.startswith("bunker://"):
        uri = uri[9:]
    parts = uri.split("?")
    bunker_pubkey = parts[0]
    relays = []
    secret = ""
    for param in parts[1].split("&"):
        if "=" in param:
            key, value = param.split("=", 1)
            if key == "relay":
                relays.append(value.rstrip("/"))
            elif key == "secret":
                secret = value
    return bunker_pubkey, relays, secret
```

---

## Event Communication Flow

### Step-by-Step

```
1. CLIENT sends request → Kind 24133 event
   - pubkey = CLIENT's pubkey
   - tags = [["p", BUNKER_PUBKEY]]
   - content = NIP-44 encrypted request JSON

2. BUNKER receives, validates, approves (user clicks "Allow")

3. BUNKER sends response → Kind 24133 event
   - pubkey = BUNKER's pubkey
   - tags = [["p", CLIENT_PUBKEY]]
   - content = NIP-44 encrypted response JSON

4. CLIENT receives response, decrypts, processes
```

### Event Direction (CRITICAL)

| Direction | Event pubkey | p-tag | Who sends |
|-----------|-------------|-------|-----------|
| Request | Client | [["p", Bunker]] | CLIENT |
| Response | Bunker | [["p", Client]] | BUNKER |

---

## Event Format (Kind 24133)

### Client Request Event
```json
{
  "kind": 24133,
  "pubkey": "<client_pubkey_hex>",
  "created_at": 1234567890,
  "content": "<nip44_encrypted_json>",
  "tags": [["p", "<bunker_pubkey_hex>"]],
  "id": "<event_id>",
  "sig": "<signature>"
}
```

### Bunker Response Event
```json
{
  "kind": 24133,
  "pubkey": "<bunker_pubkey_hex>",
  "created_at": 1234567890,
  "content": "<nip44_encrypted_json>",
  "tags": [["p", "<client_pubkey_hex>"]],
  "id": "<event_id>",
  "sig": "<signature>"
}
```

### Encrypted Content Format

**Request JSON before encryption:**
```json
{
  "id": "unique_request_id",
  "method": "connect",
  "params": ["<client_pubkey>", "<secret>", "get_public_key,sign_event,nip44_encrypt,nip44_decrypt"]
}
```

**Response JSON after decryption:**
```json
{
  "id": "unique_request_id",
  "result": "ack",
  "error": null
}
```

---

## NIP-44 Encryption

### Parameters
```python
nip44_encrypt(secret_key, recipient_pubkey, plaintext, Nip44Version.V2)
#          (bytes,       PublicKey,            str,         enum)
```

### Encryption Target
- **Client encrypts TO bunker** using bunker's pubkey
- **Bunker encrypts TO client** using client's pubkey

### Decryption (CRITICAL)
- **Client decrypts bunker responses** using `client_sk + bunker_pubkey`

```python
# Decrypt bunker's response
decrypted = nip44_decrypt(
    client_sk,           # Client's secret key
    bunker_pubkey,       # Bunker's public key (from URI)
    response_content
)
```

---
```python
from nostr_sdk import nip44_encrypt, PublicKey, Nip44Version, Keys
import json

# Client encrypts request TO bunker
request = {
    "id": "req_123",
    "method": "connect", 
    "params": [client_pubkey, secret, "get_public_key,sign_event"]
}
client_sk = Keys.parse(client_nsec_hex)
ciphertext = nip44_encrypt(
    client_sk.secret_key(),
    PublicKey.parse(bunker_pubkey),
    json.dumps(request),
    Nip44Version.V2
)

# Bunker decrypts with its own key
bunker_request = json.loads(nip44_decrypt(bunker_sk, client_pubkey, ciphertext))
```

---

## Subscription Filters

### Client Subscribe to Responses
```json
["REQ", "subscription_id", {
  "kinds": [24133],
  "#p": ["<client_pubkey_hex>"],
  "since": <unix_timestamp>
}]
```

**Key points:**
- Use `#p` (p-tag filter) to receive events tagged TO your client
- `since` should include events from ~10 seconds ago (ephemeral events may not persist)

### From Amber Source (NotificationSubscription.kt)
```kotlin
Filter(
    kinds = listOf(NostrConnectEvent.KIND),  // 24133
    tags = mapOf("p" to listOf(connPubKey)),
    limit = 1,
    since = since,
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
  "params": ["npub1...", "base64_secret", "get_public_key,sign_event,nip44_encrypt,nip44_decrypt"]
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

### nip44_encrypt / nip44_decrypt
Encrypt/decrypt content using NIP-44.

**Request params:** `[pubkey, plaintext]` or `[pubkey, ciphertext]`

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
| `wss://nos.lol` | nos social |

### Relays to Avoid
| Relay | Issue |
|-------|-------|
| `wss://nip17.com` | NIP-42 AUTH required, may cause issues |

**From nostrconnect.org:**
> "make sure you test with relays dedicated to nip46, general purpose public relays may block ephemeral events"

---

## Code Examples

### Python (nostr-sdk) - Paste URI Flow

```python
import asyncio
import json
import websockets
from nostr_sdk import (
    Keys, EventBuilder, Kind, Tag,
    nip44_encrypt, nip44_decrypt,
    PublicKey, Nip44Version
)

# From bunker:// URI
BUNKER_URI = "bunker://699af55b...?relay=...&secret=..."
RELAYS = ["wss://relay.primal.net", "wss://relay.nip46.com"]

async def connect_from_uri(bunker_uri, relays):
    # Parse URI
    bunker_pubkey, relays, secret = parse_bunker_uri(bunker_uri)
    
    # Generate fresh client keypair for each connection
    client = Keys.generate()
    client_pk = client.public_key().to_hex()
    client_sk = client.secret_key()
    
    # Build connect request
    request = {
        "id": f"c{int(time.time() * 1000)}",
        "method": "connect",
        "params": [client_pk, secret, "get_public_key,sign_event,nip44_encrypt,nip44_decrypt"]
    }
    
    # Encrypt to bunker
    encrypted = nip44_encrypt(
        client_sk,
        PublicKey.parse(bunker_pubkey),
        json.dumps(request),
        Nip44Version.V2
    )
    
    # Build event with p-tag
    builder = EventBuilder(Kind(24133), encrypted)
    builder = builder.tags([Tag.parse(["p", bunker_pubkey])])
    event = builder.build(client.public_key()).sign_with_keys(client)
    event_json = json.loads(event.as_json())
    
    async with websockets.connect(relays[0], ping_interval=None) as ws:
        # Subscribe to responses tagged to our client key
        await ws.send(json.dumps([
            "REQ", "test",
            {"kinds": [24133], "#p": [client_pk], "since": int(time.time()) - 30}
        ]))
        await asyncio.sleep(0.3)
        
        # Send connect request
        await ws.send(json.dumps(["EVENT", event_json]))
        
        # Wait for response
        for _ in range(10):
            msg = await asyncio.wait_for(ws.recv(), timeout=2)
            data = json.loads(msg)
            
            if data[0] == "EVENT" and data[2]["pubkey"] == bunker_pubkey:
                # DECRYPT with client_sk + bunker_pubkey
                decrypted = nip44_decrypt(
                    client_sk,
                    PublicKey.parse(bunker_pubkey),
                    data[2]["content"]
                )
                response = json.loads(decrypted)
                if response.get("result") == "ack":
                    print("Connected!")
                    return client_pk, client_sk  # Save these for future requests
```

### TypeScript (nostr-tools v2)

```typescript
import { generateSecretKey, getPublicKey } from '@nostr/tools/pure'
import { BunkerSigner, createNostrConnectURI } from '@nostr/tools/nip46'
import { SimplePool } from '@nostr/tools/pool'

const localSecretKey = generateSecretKey()
const clientPubkey = getPublicKey(localSecretKey)

// Generate connection URI
const connectionUri = createNostrConnectURI({
  clientPubkey,
  relays: ['wss://relay.damus.io', 'wss://relay.primal.net'],
  secret: 'random-secret-string',
  name: 'My App'
})

// Wait for bunker to scan and approve
const pool = new SimplePool()
const signer = await BunkerSigner.fromURI(localSecretKey, connectionUri, { pool })

// Use it
const pubkey = await signer.getPublicKey()
const event = await signer.signEvent({
  kind: 1,
  tags: [],
  content: 'Hello!'
})
```

---

## Common Issues & Debugging

### Issue: "No events received"

**Possible causes:**
1. Relay not delivering to bunker - try dedicated NIP-46 relays
2. Subscription filter wrong - ensure `#p` matches client pubkey
3. Bunker not connected to same relays
4. Event format wrong - check encryption target

### Issue: "Invalid secret"

**Possible causes:**
1. Wrong secret format - should be base64 from QR
2. Secret expired or already used
3. Client keypair mismatch

### Issue: "already connected"

**Cause:** Bunker already has a stored connection for this client pubkey.

**Fix:** Generate a fresh client keypair. Each connection requires a new ephemeral key.

```python
client = Keys.generate()  # Fresh keypair
```

### Issue: Timeout

**Possible causes:**
1. Bunker not running/connected
2. User not approving request
3. Relay latency

**Fix:** Use dedicated NIP-46 relays, increase timeout to 60+ seconds

### Debug Logging

Always log:
- Full event JSON before sending
- Raw relay messages received
- Decrypted content
- Encryption keys used

---

## File Structure (Reference)

### Client Side
```
~/.dumclaw/client_keys.json
{
  "client_nsec": "hex_private_key",
  "client_npub": "hex_public_key",
  "client_secret": "base64_pairing_secret"  // from QR
}

~/.config/dumclaw/config.toml
[signing]
mode = "nip46"
bunker_pubkey = "hex..."
user_pubkey = "hex..."
relays = '["wss://..."]'
```

### Bunker Side (Amber stores)
```
/data/data/com.greenart7c3.nostrsigner/
  databases/
    <account_hexkey>.db  // Contains approved applications
```

---

## Key Takeaways

1. **Event Direction Matters** - Client sends TO bunker, bunker sends TO client
2. **p-tag Usage** - Request: client→bunker, Response: bunker→client  
3. **Encryption** - Always encrypt TO the recipient's pubkey
4. **Dedicated Relays** - Use NIP-46 specific relays for best results
5. **Same Keypair = Same Session** - Store client_nsec for reconnection
6. **Ack Format** - Can be `"ack"` or `"secret, "` with trailing comma
