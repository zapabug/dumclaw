#!/usr/bin/env python3
"""NIP-46 connect test - with proper event signing via nostr-sdk"""

import asyncio
import json
import hashlib
import time
import websockets

from nostr_sdk import (
    Keys, SecretKey, PublicKey, EventBuilder, Kind, Tag,
    nip44_encrypt, nip44_decrypt, Nip44Version
)

REMOTE_PUBKEY = "0945ec668afaa9ef39fec9856435a40c473c9b4f3ae5c80a51a1e934457a101c"
RELAYS = ["wss://relay.primal.net/", "wss://theforest.nostr1.com/", "wss://nostr.oxtr.dev/", "wss://nos.lol/"]
SECRET = "3aead28a-a9f6-4d75-a0d3-f50de922531c"

def serialize_event_for_id(pubkey, created_at, kind, tags, content) -> str:
    return json.dumps([0, pubkey, created_at, kind, tags, content], separators=(',', ':'))

async def main():
    print("Generating client keys...")
    client_keys = Keys.generate()
    client_sk = client_keys.secret_key()
    client_pubkey = client_keys.public_key().to_hex()
    print(f"Client pubkey: {client_pubkey}")
    
    # Build connect request (JSON-RPC)
    request = {
        "id": f"test_{int(time.time())}",
        "method": "connect",
        "params": [REMOTE_PUBKEY, SECRET, "nip44_encrypt,nip44_decrypt,sign_event:1,sign_event:4,get_public_key"]
    }
    
    encrypted = nip44_encrypt(
        client_sk,
        PublicKey.parse(REMOTE_PUBKEY),
        json.dumps(request),
        Nip44Version.V2
    )
    
    # Build and sign event using nostr-sdk
    p_tag = Tag.public_key(PublicKey.parse(REMOTE_PUBKEY))
    builder = EventBuilder(Kind(24133), encrypted).tags([p_tag])
    
    unsigned = builder.build(client_keys.public_key())
    signed = unsigned.sign_with_keys(client_keys)
    
    # Get the serialized event
    event_json = signed.as_json()
    signed_event = json.loads(event_json)
    
    print(f"\nSigned event:")
    print(f"  id: {signed_event['id']}")
    print(f"  pubkey: {signed_event['pubkey']}")
    print(f"  kind: {signed_event['kind']}")
    print(f"  sig: {signed_event['sig'][:40]}...")
    
    print(f"\nSending to {RELAYS[0]}...")
    
    try:
        async with websockets.connect(RELAYS[0]) as ws:
            await ws.send(json.dumps(["EVENT", signed_event]))
            print("EVENT sent")
            
            # Check for immediate response
            try:
                resp = await asyncio.wait_for(ws.recv(), timeout=5)
                print(f"Response: {resp}")
            except asyncio.TimeoutError:
                print("No immediate response")
            
            # Subscribe for responses
            await ws.send(json.dumps([
                "REQ", "sub1",
                {"kinds": [24133], "#p": [client_pubkey], "authors": [REMOTE_PUBKEY]}
            ]))
            print("\nSubscribed. Waiting 25s for response...")
            
            start = time.time()
            while time.time() - start < 25:
                try:
                    msg = await asyncio.wait_for(ws.recv(), timeout=5)
                    data = json.loads(msg)
                    
                    if data[0] == "EVENT":
                        print(f"\nGot EVENT from {data[2]['pubkey']}")
                        try:
                            decrypted = nip44_decrypt(
                                client_sk,
                                PublicKey.parse(data[2]["pubkey"]),
                                data[2]["content"],
                                Nip44Version.V2
                            )
                            resp_data = json.loads(decrypted)
                            print(f"Decrypted: {json.dumps(resp_data, indent=2)}")
                        except Exception as e:
                            print(f"Decrypt error: {e}")
                    elif data[0] == "EOSE":
                        print("End of stored events")
                    else:
                        print(f"Message: {data}")
                        
                except asyncio.TimeoutError:
                    print("Still waiting...")
                    
    except Exception as e:
        print(f"Connection error: {e}")

asyncio.run(main())
