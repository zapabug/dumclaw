#!/usr/bin/env python3
"""Quick NIP-46 connect test - minimal version"""

import asyncio
import json
import time
import websockets

from nostr_sdk import (
    Keys, SecretKey, PublicKey, nip44_encrypt, nip44_decrypt, Nip44Version
)

BUNKER_URI = "bunker://0945ec668afaa9ef39fec9856435a40c473c9b4f3ae5c80a51a1e934457a101c?relay=wss://relay.primal.net/&relay=wss://theforest.nostr1.com/&relay=wss://nostr.oxtr.dev/&relay=wss://nos.lol/&secret=3aead28a-a9f6-4d75-a0d3-f50de922531c"

REMOTE_PUBKEY = "0945ec668afaa9ef39fec9856435a40c473c9b4f3ae5c80a51a1e934457a101c"
RELAYS = ["wss://relay.primal.net/", "wss://theforest.nostr1.com/", "wss://nostr.oxtr.dev/", "wss://nos.lol/"]
SECRET = "3aead28a-a9f6-4d75-a0d3-f50de922531c"

async def main():
    print("Generating client keys...")
    client_keys = Keys.generate()
    client_pubkey = client_keys.public_key().to_hex()
    print(f"Client pubkey: {client_pubkey}")
    
    # Build connect request
    request = {
        "id": f"test_{int(time.time())}",
        "method": "connect",
        "params": [REMOTE_PUBKEY, SECRET, "nip44_encrypt,nip44_decrypt,sign_event:1,sign_event:4,get_public_key"]
    }
    
    encrypted = nip44_encrypt(
        client_keys.secret_key(),
        PublicKey.parse(REMOTE_PUBKEY),
        json.dumps(request),
        Nip44Version.V2
    )
    
    event = {
        "kind": 24133,
        "pubkey": client_pubkey,
        "content": encrypted,
        "tags": [["p", REMOTE_PUBKEY]],
        "created_at": int(time.time())
    }
    
    print(f"\nSending connect request...")
    print(f"REMOTE: {REMOTE_PUBKEY}")
    print(f"Content (decrypted): {json.dumps(request)}")
    
    # Try first relay
    relay = RELAYS[0]
    print(f"\nConnecting to {relay}...")
    
    try:
        async with websockets.connect(relay) as ws:
            # Send event
            await ws.send(json.dumps(["EVENT", event]))
            print("EVENT sent")
            
            # Get response
            for i in range(3):
                try:
                    resp = await asyncio.wait_for(ws.recv(), timeout=5)
                    print(f"Response: {resp}")
                except asyncio.TimeoutError:
                    print("No response yet")
                    break
            
            # Subscribe for responses
            await ws.send(json.dumps([
                "REQ", "sub1",
                {"kinds": [24133], "#p": [client_pubkey], "authors": [REMOTE_PUBKEY]}
            ]))
            print("\nSubscribed for responses. Waiting 20s...")
            
            start = time.time()
            while time.time() - start < 20:
                try:
                    msg = await asyncio.wait_for(ws.recv(), timeout=5)
                    data = json.loads(msg)
                    print(f"Message: {json.dumps(data)[:200]}...")
                except asyncio.TimeoutError:
                    print("Still waiting...")
                    
    except Exception as e:
        print(f"Error: {e}")

asyncio.run(main())
