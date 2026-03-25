#!/usr/bin/env python3
"""
Simple NIP-46 test - multi-relay signing
"""

import asyncio
import json
import time
import websockets
from nostr_sdk import Keys, SecretKey, PublicKey, EventBuilder, Kind, Tag, nip44_encrypt, nip44_decrypt, Nip44Version

BUNKER = "0945ec668afaa9ef39fec9856435a40c473c9b4f3ae5c80a51a1e934457a101c"
RELAYS = ["wss://relay.primal.net", "wss://relay.snort.social", "wss://nos.lol"]

def generate_keys():
    keys = Keys.generate()
    return keys, keys.secret_key().to_hex(), keys.public_key().to_hex()

def make_request(sk, remote_pk, client_pk, method, params):
    sk_instance = SecretKey.parse(sk) if isinstance(sk, str) else sk
    req_id = f"{method}_{int(time.time()*1000)}"
    request = {"id": req_id, "method": method, "params": params}
    encrypted = nip44_encrypt(sk_instance, PublicKey.parse(remote_pk), json.dumps(request), Nip44Version.V2)
    p_tag = Tag.public_key(PublicKey.parse(remote_pk))
    keys = Keys(sk_instance)
    builder = EventBuilder(Kind(24133), encrypted).tags([p_tag])
    signed = builder.build(keys.public_key()).sign_with_keys(keys)
    return json.loads(signed.as_json()), req_id

async def try_relay_connect(relay, sk, client_pk, remote_pk, secret, perms):
    sk_instance = SecretKey.parse(sk) if isinstance(sk, str) else sk
    try:
        async with websockets.connect(relay, ping_interval=None) as ws:
            # Subscribe
            await ws.send(json.dumps(["REQ", "s1", {"kinds": [24133], "#p": [client_pk]}]))
            await asyncio.sleep(0.3)
            
            # Connect
            event, req_id = make_request(sk, remote_pk, client_pk, "connect", [remote_pk, secret, perms])
            await ws.send(json.dumps(["EVENT", event]))
            
            for _ in range(10):
                try:
                    msg = await asyncio.wait_for(ws.recv(), timeout=5)
                    data = json.loads(msg)
                    if data[0] == "EVENT":
                        decrypted = nip44_decrypt(sk_instance, PublicKey.parse(data[2]["pubkey"]), data[2]["content"])
                        resp = json.loads(decrypted)
                        if resp.get("result") == "ack":
                            return True, relay, client_pk, sk
                except asyncio.TimeoutError:
                    continue
    except Exception as e:
        return False, relay, str(e)
    return False, relay, "timeout"

async def main():
    keys, sk, pk = generate_keys()
    
    print("="*60)
    print("NIP-46 Multi-Relay Test")
    print("="*60)
    print(f"Client: {pk}")
    print(f"Relay: All three")
    print()
    
    perms = "get_public_key,sign_event:1,sign_event:4"
    secret = "test_secret"
    
    # Try all relays
    print("Trying all relays...")
    tasks = [try_relay_connect(r, sk, pk, BUNKER, secret, perms) for r in RELAYS]
    results = await asyncio.gather(*tasks)
    
    success = None
    for ok, relay, data in results:
        if ok:
            print(f"✓ {relay} - connected!")
            success = data
            break
        else:
            print(f"✗ {relay} - {data}")
    
    if not success:
        print("\nNo relay connected!")
        return
    
    client_pk, sk = success
    print(f"\nConnected via {relay}")
    
    # Try signing on the connected relay
    print("\nSigning kind:1 note...")
    print(">>> APPROVE IN AMBER <<<")
    
    event_data = {
        "kind": 1,
        "pubkey": BUNKER,
        "created_at": int(time.time()),
        "tags": [],
        "content": "Test from multi-relay!"
    }
    
    event, req_id = make_request(sk, BUNKER, client_pk, "sign_event", [event_data])
    
    async with websockets.connect(relay, ping_interval=None) as ws:
        await ws.send(json.dumps(["REQ", "s2", {"kinds": [24133], "#p": [client_pk]}]))
        await asyncio.sleep(0.3)
        await ws.send(json.dumps(["EVENT", event]))
        
        for i in range(30):
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=5)
                data = json.loads(msg)
                if data[0] == "EVENT":
                    decrypted = nip44_decrypt(SecretKey.parse(sk), PublicKey.parse(data[2]["pubkey"]), data[2]["content"])
                    resp = json.loads(decrypted)
                    if resp.get("id") == req_id:
                        if resp.get("result"):
                            signed = json.loads(resp["result"])
                            print(f"*** SIGNED! id: {signed['id'][:16]}... ***")
                            await ws.send(json.dumps(["EVENT", signed]))
                            print("Published!")
                        else:
                            print(f"Error: {resp.get('error')}")
                        break
            except asyncio.TimeoutError:
                print(".", end="")

if __name__ == "__main__":
    asyncio.run(main())
