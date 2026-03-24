#!/usr/bin/env python3
"""NIP-46 connect test - multi-relay with longer wait"""

import asyncio
import json
import time
import websockets

from nostr_sdk import (
    Keys, SecretKey, PublicKey, EventBuilder, Kind, Tag,
    nip44_encrypt, nip44_decrypt, Nip44Version
)

REMOTE_PUBKEY = "0945ec668afaa9ef39fec9856435a40c473c9b4f3ae5c80a51a1e934457a101c"
RELAYS = ["wss://relay.primal.net/", "wss://theforest.nostr1.com/", "wss://nostr.oxtr.dev/", "wss://nos.lol/"]
SECRET = "3aead28a-a9f6-4d75-a0d3-f50de922531c"

async def send_and_subscribe(ws, client_keys, client_pubkey):
    """Send event and subscribe for response."""
    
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
    
    # Build and sign event
    p_tag = Tag.public_key(PublicKey.parse(REMOTE_PUBKEY))
    builder = EventBuilder(Kind(24133), encrypted).tags([p_tag])
    unsigned = builder.build(client_keys.public_key())
    signed = unsigned.sign_with_keys(client_keys)
    signed_event = json.loads(signed.as_json())
    
    print(f"Signed event id: {signed_event['id'][:16]}...")
    
    # Send event
    await ws.send(json.dumps(["EVENT", signed_event]))
    resp = await asyncio.wait_for(ws.recv(), timeout=10)
    print(f"  {resp}")
    
    # Subscribe - note: we listen for events WHERE WE are in the p tag
    await ws.send(json.dumps([
        "REQ", "listen",
        {"kinds": [24133], "#p": [client_pubkey]}
    ]))
    
    return signed_event["id"]

async def listen_for_response(ws, client_keys, timeout=60):
    """Listen for bunker response."""
    print(f"\nListening for responses (timeout: {timeout}s)...")
    print("Make sure to APPROVE the connection in your wallet NOW!\n")
    
    start = time.time()
    responses = []
    
    while time.time() - start < timeout:
        try:
            msg = await asyncio.wait_for(ws.recv(), timeout=5)
            data = json.loads(msg)
            
            if data[0] == "EVENT":
                event = data[2]
                print(f"[{int(time.time()-start)}s] Got EVENT from {event['pubkey'][:16]}...")
                
                try:
                    decrypted = nip44_decrypt(
                        client_keys.secret_key(),
                        PublicKey.parse(event["pubkey"]),
                        event["content"],
                        Nip44Version.V2
                    )
                    resp_data = json.loads(decrypted)
                    print(f"    Decrypted: {json.dumps(resp_data, indent=2)[:500]}")
                    responses.append(resp_data)
                except Exception as e:
                    print(f"    Decrypt error: {e}")
                    
            elif data[0] == "EOSE":
                print(f"[{int(time.time()-start)}s] End of stored events")
            elif data[0] == "NOTICE":
                print(f"NOTICE: {data[1]}")
                
        except asyncio.TimeoutError:
            elapsed = int(time.time() - start)
            if elapsed % 10 == 0:
                print(f"Still waiting... ({elapsed}s)")
    
    return responses

async def main():
    print("="*60)
    print("NIP-46 Connection Test - Multi-Relay")
    print("="*60)
    
    # Generate keys
    client_keys = Keys.generate()
    client_pubkey = client_keys.public_key().to_hex()
    print(f"\nClient pubkey: {client_pubkey}")
    print(f"Target bunker: {REMOTE_PUBKEY}")
    print(f"Secret: {SECRET[:20]}...")
    
    # Try each relay
    for relay in RELAYS:
        print(f"\n{'='*40}")
        print(f"Trying relay: {relay}")
        print("="*40)
        
        try:
            async with websockets.connect(relay) as ws:
                event_id = await send_and_subscribe(ws, client_keys, client_pubkey)
                responses = await listen_for_response(ws, client_keys, timeout=20)
                
                if responses:
                    print(f"\n*** Got {len(responses)} response(s)! ***")
                    break
                else:
                    print("No response from this relay")
                    
        except Exception as e:
            print(f"Error: {e}")
    
    if not responses:
        print("\n" + "="*60)
        print("No response from any relay.")
        print("Possible reasons:")
        print("1. User hasn't approved the connection in wallet")
        print("2. Bunker hasn't received the request")
        print("3. Response sent on different relay")
        print("="*60)

responses = []

if __name__ == "__main__":
    asyncio.run(main())
