#!/usr/bin/env python3
"""Full test: Connect and sign with fresh secret."""

import asyncio
import json
import time
from nostr_sdk import (
    Keys, SecretKey, PublicKey, EventBuilder, Kind, Tag,
    nip44_encrypt, nip44_decrypt, Nip44Version
)
import websockets

# User will provide fresh secret
REMOTE_PK = "0945ec668afaa9ef39fec9856435a40c473c9b4f3ae5c80a51a1e934457a101c"
RELAYS = ["wss://relay.primal.net", "wss://theforest.nostr1.com", "wss://nostr.oxtr.dev"]

async def send_request(relay, method, params, client_keys, remote_pk, timeout=30):
    sk = client_keys.secret_key()
    client_pk = client_keys.public_key().to_hex()
    req_id = f"{method}_{int(time.time()*1000)}"
    
    request = {"id": req_id, "method": method, "params": params}
    encrypted = nip44_encrypt(sk, PublicKey.parse(remote_pk), json.dumps(request), Nip44Version.V2)
    p_tag = Tag.public_key(PublicKey.parse(remote_pk))
    builder = EventBuilder(Kind(24133), encrypted).tags([p_tag])
    signed = builder.build(client_keys.public_key()).sign_with_keys(client_keys)
    event = json.loads(signed.as_json())
    
    sub_id = f"sub_{req_id}"
    
    async with websockets.connect(relay, ping_interval=None) as ws:
        await ws.send(json.dumps([
            "REQ", sub_id,
            {"kinds": [24133], "#p": [client_pk], "since": int(time.time())}
        ]))
        await asyncio.sleep(0.3)
        
        await ws.send(json.dumps(["EVENT", event]))
        
        start = time.time()
        while time.time() - start < timeout:
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=5)
                data = json.loads(msg)
                
                if data[0] == "EVENT" and data[2]["pubkey"] == remote_pk:
                    content = data[2]["content"]
                    decrypted = nip44_decrypt(sk, PublicKey.parse(remote_pk), content)
                    response = json.loads(decrypted)
                    if response.get("id") == req_id:
                        return response
            except asyncio.TimeoutError:
                continue
    return None

async def main():
    print("=== Full NIP-46 Test with Fresh Connection ===\n")
    
    # Generate fresh keys
    client_keys = Keys.generate()
    print(f"Client PK: {client_keys.public_key().to_hex()}")
    print(f"Client SK: {client_keys.secret_key().to_hex()}\n")
    
    print("="*60)
    print("Paste the bunker URI with fresh secret:")
    print("="*60)
    print("\nWaiting for input...")
    
    import sys
    secret = input().strip()
    
    # Step 1: Connect
    print("\n[1] Connecting...")
    resp = await send_request(
        RELAYS[0], "connect",
        [REMOTE_PK, secret, "get_public_key,sign_event:1,sign_event:4"],
        client_keys, REMOTE_PK, timeout=30
    )
    
    if resp and resp.get("result") == "ack":
        print("✓ Connected!")
    else:
        print(f"✗ Connect failed: {resp}")
        return
    
    # Step 2: Get public key
    print("\n[2] Getting public key...")
    resp = await send_request(
        RELAYS[0], "get_public_key", [],
        client_keys, REMOTE_PK
    )
    
    if resp and resp.get("result"):
        user_pk = resp["result"]
        print(f"✓ User pubkey: {user_pk}")
    else:
        print(f"✗ get_public_key failed: {resp}")
    
    # Step 3: Sign event
    print("\n[3] Signing event...")
    print("   Watch Amber for prompt!")
    
    event_data = {
        "kind": 1,
        "created_at": int(time.time()),
        "tags": [],
        "content": "Hello from NIP-46 full test!"
    }
    
    resp = await send_request(
        RELAYS[0], "sign_event", [json.dumps(event_data)],
        client_keys, REMOTE_PK, timeout=60
    )
    
    if resp and resp.get("result"):
        result = json.loads(resp["result"])
        print(f"✓ Signed event:")
        print(f"   ID: {result['id']}")
        print(f"   Content: {result['content']}")
        print(f"   Pubkey: {result['pubkey']}")
        print(f"   Sig: {result['sig'][:32]}...")
    elif resp and resp.get("error"):
        print(f"✗ Error: {resp['error']}")
    else:
        print("✗ No response")

if __name__ == "__main__":
    asyncio.run(main())
