#!/usr/bin/env python3
"""
NIP-46 Connection via QR Code

Generates a nostrconnect:// URI and displays it as a QR code
for the wallet to scan and establish a new connection.
"""

import asyncio
import json
import time
import secrets
import sys
from urllib.parse import urlencode

sys.path.insert(0, '/home/lfg/Git/dumclaw/src')

from nostr_sdk import Keys, SecretKey, PublicKey, EventBuilder, Kind, Tag, nip44_encrypt, nip44_decrypt, Nip44Version
import websockets

try:
    import qrcode
    QR_AVAILABLE = True
except ImportError:
    QR_AVAILABLE = False

BOLD = "\033[1m"
RESET = "\033[0m"
CYAN = "\033[36m"
GREEN = "\033[32m"

RELAYS = ["wss://relay.primal.net"]


def generate_nostrconnect_uri(client_pubkey: str, relays: list, secret: str) -> str:
    """Generate nostrconnect:// URI."""
    params = {
        "relay": "&relay=".join(relays),
        "secret": secret,
        "name": "Dumclaw",
        "perms": "sign_event:1,sign_event:4,get_public_key"
    }
    return f"nostrconnect://{client_pubkey}?{urlencode(params)}"


def display_qr(uri: str):
    """Display QR code in terminal."""
    print(f"\n{GREEN}{'='*60}{RESET}")
    print(f"{GREEN}  SCAN THIS QR CODE WITH YOUR NOSTR WALLET{GREEN}{RESET}")
    print(f"{GREEN}{'='*60}{RESET}\n")
    
    qr = qrcode.QRCode(version=1, box_size=3, border=2)
    qr.add_data(uri)
    qr.make(fit=True)
    
    # Print ASCII QR
    for row in qr.get_matrix():
        line = ""
        for cell in row:
            line += "██" if cell else "  "
        print(f"  {line}")
    
    print(f"\n{CYAN}URI (for copy-paste):{RESET}")
    # Wrap long URI
    for i in range(0, len(uri), 70):
        print(f"  {uri[i:i+70]}")
    
    print(f"\n{GREEN}Waiting for wallet to scan...{RESET}\n")


async def wait_for_connect_response(client_keys, client_pubkey, relays, timeout=180):
    """Wait for bunker to send connect response after QR scan."""
    client_sk = client_keys.secret_key()
    
    for relay in relays:
        try:
            print(f"{BOLD}[NIP-46]{RESET} Listening on {relay}...")
            
            async with websockets.connect(relay) as ws:
                # Subscribe for connect response (bunker will send event with p=client_pubkey)
                await ws.send(json.dumps([
                    "REQ", "connect_response",
                    {"kinds": [24133], "#p": [client_pubkey], "limit": 5}
                ]))
                
                start = time.time()
                while time.time() - start < timeout:
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=5)
                        data = json.loads(msg)
                        
                        if data[0] == "EVENT":
                            event = data[2]
                            try:
                                decrypted = nip44_decrypt(client_sk, PublicKey.parse(event["pubkey"]), event["content"])
                                response = json.loads(decrypted)
                                
                                # Look for connect response
                                if response.get("method") == "connect" and response.get("result"):
                                    return response, client_keys, client_pubkey
                                    
                            except Exception as e:
                                print(f"  Decrypt error: {e}")
                                
                        elif data[0] == "EOSE":
                            elapsed = int(time.time() - start)
                            print(f"  Waiting... ({elapsed}s)")
                            
                    except asyncio.TimeoutError:
                        pass
                        
        except Exception as e:
            print(f"  Error: {e}")
            
    return None


async def get_public_key(client_keys, client_pubkey, remote_pubkey, relay):
    """Get user's public key."""
    client_sk = client_keys.secret_key()
    p_tag = Tag.public_key(PublicKey.parse(remote_pubkey))
    
    async with websockets.connect(relay) as ws:
        await ws.send(json.dumps([
            "REQ", "getpk", {"kinds": [24133], "#p": [client_pubkey], "since": int(time.time())}
        ]))
        await asyncio.sleep(0.3)
        
        req_id = f"gpk_{int(time.time()*1000)}"
        request = {"id": req_id, "method": "get_public_key", "params": []}
        encrypted = nip44_encrypt(client_sk, PublicKey.parse(remote_pubkey), json.dumps(request), Nip44Version.V2)
        builder = EventBuilder(Kind(24133), encrypted).tags([p_tag])
        signed = builder.build(client_keys.public_key()).sign_with_keys(client_keys)
        await ws.send(json.dumps(["EVENT", json.loads(signed.as_json())]))
        
        for _ in range(20):
            msg = await asyncio.wait_for(ws.recv(), timeout=5)
            data = json.loads(msg)
            if data[0] == "EVENT":
                decrypted = nip44_decrypt(client_sk, PublicKey.parse(data[2]["pubkey"]), data[2]["content"])
                resp = json.loads(decrypted)
                if resp.get("id") == req_id:
                    return resp.get("result")


async def sign_event(client_keys, client_pubkey, remote_pubkey, relay, event_data):
    """Sign an event via NIP-46 bunker."""
    client_sk = client_keys.secret_key()
    p_tag = Tag.public_key(PublicKey.parse(remote_pubkey))
    
    async with websockets.connect(relay) as ws:
        await ws.send(json.dumps([
            "REQ", "sign", {"kinds": [24133], "#p": [client_pubkey], "since": int(time.time())}
        ]))
        await asyncio.sleep(0.3)
        
        req_id = f"sign_{int(time.time()*1000)}"
        request = {"id": req_id, "method": "sign_event", "params": [event_data]}
        encrypted = nip44_encrypt(client_sk, PublicKey.parse(remote_pubkey), json.dumps(request), Nip44Version.V2)
        builder = EventBuilder(Kind(24133), encrypted).tags([p_tag])
        signed = builder.build(client_keys.public_key()).sign_with_keys(client_keys)
        await ws.send(json.dumps(["EVENT", json.loads(signed.as_json())]))
        
        for _ in range(60):  # Wait up to 5 minutes for approval
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=5)
                data = json.loads(msg)
                if data[0] == "EVENT":
                    decrypted = nip44_decrypt(client_sk, PublicKey.parse(data[2]["pubkey"]), data[2]["content"])
                    resp = json.loads(decrypted)
                    if resp.get("id") == req_id:
                        if resp.get("result"):
                            return json.loads(resp["result"])
                        else:
                            raise Exception(resp.get("error", "Unknown error"))
            except asyncio.TimeoutError:
                print(".", end="", flush=True)
    return None


async def main():
    print(f"\n{BOLD}{'='*60}{RESET}")
    print(f"{BOLD}NIP-46 QR Code Connection{RESET}")
    print(f"{'='*60}\n")
    
    # Generate client keys
    print("Generating client keys...")
    client_keys = Keys.generate()
    client_pubkey = client_keys.public_key().to_hex()
    client_sk_hex = client_keys.secret_key().to_hex()
    
    print(f"Client pubkey: {client_pubkey}")
    print(f"Save this secret to reconnect: {client_sk_hex}")
    
    # Generate random secret for this connection
    secret = secrets.token_hex(16)
    
    # Generate URI
    uri = generate_nostrconnect_uri(client_pubkey, RELAYS, secret)
    
    # Display QR
    display_qr(uri)
    
    # Wait for connect response
    print(f"{BOLD}[NIP-46]{RESET} Waiting for wallet to scan and approve...")
    
    result = await wait_for_connect_response(client_keys, client_pubkey, RELAYS)
    
    if not result:
        print(f"\n{BOLD}[NIP-46]{RESET} Timeout - wallet didn't respond")
        return
    
    print(f"\n{GREEN}✓ Connection established!{RESET}")
    
    # Now get public key
    print(f"\n{BOLD}[NIP-46]{RESET} Getting public key...")
    user_pubkey = await get_public_key(client_keys, client_pubkey, client_pubkey, RELAYS[0])
    print(f"User pubkey: {user_pubkey}")
    
    # Test signing
    print(f"\n{BOLD}[NIP-46]{RESET} Testing event signing...")
    print(f"{BOLD}>>> APPROVE signing in wallet! <<<{RESET}")
    
    unsigned = EventBuilder.text_note("Hello from Dumclaw via NIP-46 QR! 🎉").build(PublicKey.parse(user_pubkey))
    unsigned_json = json.loads(unsigned.as_json())
    unsigned_json["created_at"] = int(time.time())
    
    signed = await sign_event(client_keys, client_pubkey, client_pubkey, RELAYS[0], unsigned_json)
    
    if signed:
        print(f"\n{GREEN}✓ Event signed!{RESET}")
        print(f"  id: {signed['id']}")
        print(f"  sig: {signed['sig'][:40]}...")
        
        # Publish
        async with websockets.connect(RELAYS[0]) as ws:
            await ws.send(json.dumps(["EVENT", signed]))
            ok = await asyncio.wait_for(ws.recv(), timeout=5)
            print(f"\n{GREEN}✓ Published! {ok}{RESET}")
    else:
        print(f"\n{BOLD}[NIP-46]{RESET} Signing timed out")
    
    print(f"\n{GREEN}{'='*60}{RESET}")
    print(f"{GREEN}Connection details saved:{RESET}")
    print(f"  Client secret: {client_sk_hex}")
    print(f"  User pubkey: {user_pubkey}")
    print(f"{GREEN}{'='*60}{RESET}")


if __name__ == "__main__":
    if not QR_AVAILABLE:
        print("Please install qrcode: pip install qrcode[pil]")
        sys.exit(1)
    asyncio.run(main())
