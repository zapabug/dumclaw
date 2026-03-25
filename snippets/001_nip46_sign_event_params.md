# NIP-46 Remote Signing Quickstart

## Overview

NIP-46 enables your Nostr app to request event signing from a remote signer
(like Amber on Android) without exposing private keys. The signer runs on the
user's device and prompts them to approve each signing request.

## Common Pitfalls (TL;DR)

1. **Params must be JSON strings** - `params: [json.dumps(event)]`, not `[event]`
2. **Subscribe BEFORE sending** - Listen for response before sending request
3. **Use `since` filter** - Without it, relay returns cached events instead of waiting
4. **Don't include `pubkey` in event** - The signer sets this
5. **Secret is single-use** - Each connection attempt consumes the secret
6. **Use `ping_interval=None`** - Default websockets keepalive interferes with NIP-46

## Full Working Example

```python
import asyncio
import json
import time
from nostr_sdk import (
    Keys, SecretKey, PublicKey, EventBuilder, Kind, Tag,
    nip44_encrypt, nip44_decrypt, Nip44Version
)
import websockets

RELAY = "wss://relay.primal.net"
REMOTE_PK = "0945ec668afaa9ef39fec9856435a40c473c9b4f3ae5c80a51a1e934457a101c"
SECRET = "your-single-use-secret-from-bunker-uri"
CLIENT_PK = "your-client-public-key-hex"

async def sign_event(content: str, client_keys: Keys) -> dict:
    sk = client_keys.secret_key()
    client_pk = client_keys.public_key().to_hex()
    
    # Event data WITHOUT pubkey - signer fills this in
    event_data = {
        "kind": 1,
        "created_at": int(time.time()),
        "tags": [],
        "content": content
    }
    
    # Request with JSON string in params (NOT dict!)
    req_id = f"sign_{int(time.time()*1000)}"
    request = {
        "id": req_id,
        "method": "sign_event",
        "params": [json.dumps(event_data)]  # JSON string!
    }
    
    # Encrypt request
    encrypted = nip44_encrypt(
        sk, 
        PublicKey.parse(REMOTE_PK), 
        json.dumps(request), 
        Nip44Version.V2
    )
    
    # Build kind:24133 event
    p_tag = Tag.public_key(PublicKey.parse(REMOTE_PK))
    builder = EventBuilder(Kind(24133), encrypted).tags([p_tag])
    signed = builder.build(client_keys.public_key()).sign_with_keys(client_keys)
    event = json.loads(signed.as_json())
    
    # Connect and communicate
    async with websockets.connect(RELAY, ping_interval=None) as ws:
        # Subscribe FIRST with since filter for fresh events
        await ws.send(json.dumps([
            "REQ", f"sub_{req_id}",
            {"kinds": [24133], "#p": [client_pk], "since": int(time.time())}
        ]))
        await asyncio.sleep(0.3)  # Small delay to ensure sub registers
        
        # THEN send request
        await ws.send(json.dumps(["EVENT", event]))
        
        # Wait for response
        start = time.time()
        while time.time() - start < 60:
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=5)
                data = json.loads(msg)
                
                if data[0] == "EVENT" and data[2]["pubkey"] == REMOTE_PK:
                    decrypted = nip44_decrypt(
                        sk, 
                        PublicKey.parse(REMOTE_PK), 
                        data[2]["content"]
                    )
                    response = json.loads(decrypted)
                    
                    if response.get("id") == req_id:
                        if response.get("result"):
                            return json.loads(response["result"])
                        else:
                            raise Exception(f"Sign failed: {response.get('error')}")
                            
            except asyncio.TimeoutError:
                continue
        
        raise Exception("Sign request timed out")

# Usage
client_keys = Keys.generate()
signed_event = asyncio.run(sign_event("Hello!", client_keys))
print(f"Signed! ID: {signed_event['id']}")
```

## Key Protocol Details

### Bunker URI Format

```
bunker://<remote-signer-pubkey>?relay=wss://relay.example/&secret=<secret>
```

The secret is single-use. Generate a fresh one for each new connection attempt.

### Event Format

Events sent to `sign_event` should NOT include:
- `pubkey` - signer fills this in with user's key
- `id` - signer computes this
- `sig` - signer generates this

Include only: `kind`, `content`, `tags`, `created_at`

### Permission Strings

```
connect,<remote-pk>,<secret>,get_public_key,sign_event:1,sign_event:4
```

Format: `method:kind` for signing permissions.

## nostr-sdk API Notes

```python
# Key generation
keys = Keys.generate()
sk = keys.secret_key().to_hex()
pk = keys.public_key().to_hex()

# Parse existing key
keys = Keys(SecretKey.parse(sk_hex))

# NIP-44 encryption (4 args)
encrypted = nip44_encrypt(sk, their_pk, content, Nip44Version.V2)

# NIP-44 decryption (3 args - no version)
decrypted = nip44_decrypt(sk, their_pk, encrypted_payload)
```

## Debugging Tips

### If request times out:
1. Check if wallet is showing the signing prompt
2. Verify `since` filter is set (relay otherwise returns cached events)
3. Ensure subscription is BEFORE sending request
4. Check if `pubkey` was included in event data (shouldn't be)

### If get_public_key returns bunker's key:
1. This is normal for self-hosted bunker
2. The signed event's `pubkey` field shows the actual signing key

### If connection fails with "already connected":
1. Secret was already used - generate a new one
2. Old connections may persist; wallet may need app restart

## Date

2026-03-25

## Tags

n=46, signing, remote-signer, amber, quickstart
