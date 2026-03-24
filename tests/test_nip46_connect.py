#!/usr/bin/env python3
"""
NIP-46 Connection Test
Tests connecting to a NIP-46 bunker (remote signer).
"""

import asyncio
import json
import time
import re
from typing import Dict, List, Optional, Tuple

try:
    from nostr_sdk import (
        Keys, SecretKey, PublicKey, Kind,
        nip44_encrypt, nip44_decrypt, Nip44Version,
        Tag, Timestamp
    )
except ImportError:
    print("ERROR: nostr-sdk not installed. Run: pip install nostr-sdk")
    exit(1)

BUNKER_URI = "bunker://0945ec668afaa9ef39fec9856435a40c473c9b4f3ae5c80a51a1e934457a101c?relay=wss://relay.primal.net/&relay=wss://theforest.nostr1.com/&relay=wss://nostr.oxtr.dev/&relay=wss://nos.lol/&secret=3aead28a-a9f6-4d75-a0d3-f50de922531c"

BOLD = "\033[1m"
RESET = "\033[0m"


def parse_bunker_uri(uri: str) -> Dict:
    """Parse bunker:// URI into components."""
    match = re.match(r"bunker://([a-f0-9]+)\?(.*)", uri)
    if not match:
        raise ValueError(f"Invalid bunker URI: {uri}")
    
    remote_pubkey = match.group(1)
    query_string = match.group(2)
    
    params = {}
    for pair in query_string.split("&"):
        if "=" in pair:
            key, value = pair.split("=", 1)
            if key == "relay":
                if "relays" not in params:
                    params["relays"] = []
                params["relays"].append(value)
            else:
                params[key] = value
    
    return {
        "remote_pubkey": remote_pubkey,
        "relays": params.get("relays", []),
        "secret": params.get("secret", "")
    }


async def send_ws_message(ws, message: dict) -> Optional[dict]:
    """Send message and wait for response."""
    await ws.send(json.dumps(message))
    
    try:
        response = await asyncio.wait_for(ws.recv(), timeout=30)
        return json.loads(response)
    except asyncio.TimeoutError:
        return None


async def connect_to_bunker(bunker_info: Dict) -> Tuple[Keys, str]:
    """
    Connect to NIP-46 bunker and get user's public key.
    
    Returns:
        Tuple of (client_keys, user_pubkey)
    """
    import websockets
    
    remote_pubkey = bunker_info["remote_pubkey"]
    relays = bunker_info["relays"]
    secret = bunker_info["secret"]
    
    print(f"{BOLD}[NIP-46]{RESET} Remote signer: {remote_pubkey}")
    print(f"{BOLD}[NIP-46]{RESET} Relays: {relays}")
    print(f"{BOLD}[NIP-46]{RESET} Secret: {secret}")
    
    # Generate client keypair (ephemeral)
    client_keys = Keys.generate()
    client_pubkey = client_keys.public_key().to_hex()
    print(f"{BOLD}[NIP-46]{RESET} Generated client pubkey: {client_pubkey}")
    
    # Build connect request
    request_id = f"req_{int(time.time() * 1000)}"
    connect_params = [remote_pubkey, secret, "nip44_encrypt,nip44_decrypt,sign_event:1,sign_event:4,get_public_key"]
    
    request = {
        "id": request_id,
        "method": "connect",
        "params": connect_params
    }
    
    encrypted_content = nip44_encrypt(
        client_keys.secret_key(),
        PublicKey.parse(remote_pubkey),
        json.dumps(request),
        Nip44Version.V2
    )
    
    # Send connect request to all relays
    connect_event = {
        "kind": 24133,
        "pubkey": client_pubkey,
        "content": encrypted_content,
        "tags": [["p", remote_pubkey]],
        "created_at": int(time.time())
    }
    
    print(f"\n{BOLD}[NIP-46]{RESET} Sending connect request to {len(relays)} relays...")
    print(f"{BOLD}[NIP-46]{RESET} → Please APPROVE in your wallet NOW!")
    
    # Connect to first relay and subscribe
    connected = False
    for relay_url in relays:
        try:
            print(f"{BOLD}[NIP-46]{RESET} Connecting to {relay_url}...")
            
            async with websockets.connect(relay_url) as ws:
                # Send the connect event
                await ws.send(json.dumps(["EVENT", connect_event]))
                print(f"{BOLD}[NIP-46]{RESET} Sent EVENT to {relay_url}")
                
                # Wait for OK response
                ok_response = await asyncio.wait_for(ws.recv(), timeout=10)
                print(f"{BOLD}[NIP-46]{RESET} Response: {ok_response}")
                
                # Subscribe to responses (filter by client pubkey in p tag)
                subscribe_msg = [
                    "REQ",
                    "nip46_sub",
                    {
                        "kinds": [24133],
                        "#p": [client_pubkey],
                        "authors": [remote_pubkey],
                        "limit": 5
                    }
                ]
                await ws.send(json.dumps(subscribe_msg))
                print(f"{BOLD}[NIP-46]{RESET} Subscribed for responses...")
                
                connected = True
                
                # Wait for connect response
                print(f"{BOLD}[NIP-46]{RESET} Waiting for connect response...")
                
                for i in range(30):  # Wait up to 30 seconds
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=5)
                        data = json.loads(msg)
                        
                        if data[0] == "EVENT":
                            event = data[2]
                            print(f"{BOLD}[NIP-46]{RESET} Got response event from {event['pubkey']}")
                            
                            # Decrypt and parse
                            try:
                                decrypted = nip44_decrypt(
                                    client_keys.secret_key(),
                                    PublicKey.parse(event["pubkey"]),
                                    event["content"],
                                    Nip44Version.V2
                                )
                                response = json.loads(decrypted)
                                print(f"{BOLD}[NIP-46]{RESET} Response: {json.dumps(response, indent=2)}")
                                
                                if response.get("result") == "ack":
                                    print(f"\n{BOLD}[NIP-46]{RESET} ✓ Connection ACKNOWLEDGED!")
                                    
                                    # Now get the public key
                                    await ws.send(json.dumps(["CLOSE", "nip46_sub"]))
                                    
                                    # Subscribe again for get_public_key response
                                    await ws.send(json.dumps([
                                        "REQ",
                                        "getkey_sub",
                                        {
                                            "kinds": [24133],
                                            "#p": [client_pubkey],
                                            "authors": [remote_pubkey],
                                            "limit": 5
                                        }
                                    ]))
                                    
                                    # Send get_public_key request
                                    pk_request_id = f"req_{int(time.time() * 1000)}"
                                    pk_request = {
                                        "id": pk_request_id,
                                        "method": "get_public_key",
                                        "params": []
                                    }
                                    
                                    encrypted_pk = nip44_encrypt(
                                        client_keys.secret_key(),
                                        PublicKey.parse(remote_pubkey),
                                        json.dumps(pk_request),
                                        Nip44Version.V2
                                    )
                                    
                                    pk_event = {
                                        "kind": 24133,
                                        "pubkey": client_pubkey,
                                        "content": encrypted_pk,
                                        "tags": [["p", remote_pubkey]],
                                        "created_at": int(time.time())
                                    }
                                    
                                    await ws.send(json.dumps(["EVENT", pk_event]))
                                    print(f"{BOLD}[NIP-46]{RESET} Sent get_public_key request...")
                                    
                                    # Wait for response
                                    for j in range(20):
                                        msg = await asyncio.wait_for(ws.recv(), timeout=5)
                                        data = json.loads(msg)
                                        
                                        if data[0] == "EVENT":
                                            event = data[2]
                                            decrypted = nip44_decrypt(
                                                client_keys.secret_key(),
                                                PublicKey.parse(event["pubkey"]),
                                                event["content"],
                                                Nip44Version.V2
                                            )
                                            response = json.loads(decrypted)
                                            
                                            if "result" in response:
                                                user_pubkey = response["result"]
                                                print(f"\n{BOLD}[NIP-46]{RESET} ✓ User pubkey: {user_pubkey}")
                                                return client_keys, user_pubkey
                                    
                                    break
                                    
                            except Exception as e:
                                print(f"{BOLD}[NIP-46]{RESET} Error decrypting: {e}")
                                
                        elif data[0] == "EOSE":
                            print(f"{BOLD}[NIP-46]{RESET} End of stored events")
                            
                    except asyncio.TimeoutError:
                        print(f"{BOLD}[NIP-46]{RESET} Still waiting... ({i+1}/30)")
                        continue
                
                break
                
        except Exception as e:
            print(f"{BOLD}[NIP-46]{RESET} Error with {relay_url}: {e}")
            continue
    
    if not connected:
        raise Exception("Failed to connect to any relay")
    
    raise Exception("Connection timeout - did you approve in your wallet?")


async def main():
    print(f"{BOLD}{'='*60}{RESET}")
    print(f"{BOLD}NIP-46 Bunker Connection Test{RESET}")
    print(f"{BOLD}{'='*60}{RESET}\n")
    
    # Parse the bunker URI
    bunker_info = parse_bunker_uri(BUNKER_URI)
    print(f"Parsed bunker info:")
    print(f"  Remote pubkey: {bunker_info['remote_pubkey']}")
    print(f"  Relays: {len(bunker_info['relays'])}")
    print(f"  Secret: {bunker_info['secret'][:20]}...")
    print()
    
    try:
        client_keys, user_pubkey = await connect_to_bunker(bunker_info)
        
        print(f"\n{BOLD}{'='*60}{RESET}")
        print(f"{BOLD}SUCCESS! Connected to NIP-46 bunker{RESET}")
        print(f"{BOLD}{'='*60}{RESET}")
        print(f"Client pubkey: {client_keys.public_key().to_hex()}")
        print(f"User pubkey: {user_pubkey}")
        
    except Exception as e:
        print(f"\n{BOLD}[NIP-46]{RESET} ✗ Connection failed: {e}")


if __name__ == "__main__":
    asyncio.run(main())
