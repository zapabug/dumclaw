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

### Issue: Timeout

**Possible causes:**
1. Bunker not running/connected
2. User not approving request
3. Relay latency

**Fix:** Use dedicated NIP-46 relays, increase timeout

---

## Key Takeaways

1. **Option 2** - Dumclaw generates independent ephemeral keys
2. **Save client_sk** - For persistent connections
3. **Save bunker_pubkey** - Discovered from URI or event.pubkey
4. **Two flows** - Paste (bunker→Dumclaw) and QR (Dumclaw→bunker)
5. **QR flow** - Bunker initiates, dumclaw receives and replies
6. **Permanent Connection** - Bunker keeps connection until deleted
7. **Reconnection** - Load saved keys, send requests
