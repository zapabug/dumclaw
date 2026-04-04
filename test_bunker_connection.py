#!/usr/bin/env python3
"""
Test NIP-46 bunker connection with established pairing.

Working config (as of 2026-03-30):
- Bunker: 0945ec668afaa9ef39fec9856435a40c473c9b4f3ae5c80a51a1e934457a101c
- Relays: wss://theforest.nostr1.com (primary), wss://relay.primal.net, wss://nostr.oxtr.dev
- Client keys: ~/.dumclaw/client_keys.json

KEY FEATURE: Amber-Approved Admin Actions
When user says "set admin <npub>":
1. Dumclaw requests sign_event for kind 0 with admin tag
2. Bunker forwards to Amber
3. User approves in Amber (prevents prompt injection!)
4. Bunker signs and returns event
5. Dumclaw extracts admin npub, saves to config
"""

import asyncio
import websockets
import json
import time
from nostr_sdk import (
    Keys,
    EventBuilder,
    Kind,
    Tag,
    nip44_encrypt,
    nip44_decrypt,
    Nip44Version,
    PublicKey,
)

RELAYS = ["wss://theforest.nostr1.com", "wss://relay.primal.net", "wss://nostr.oxtr.dev"]


async def test_connection():
    """Test connection to bunker."""
    with open("/home/lfg/.dumclaw/client_keys.json") as f:
        k = json.load(f)
    # Use client_nsec (hex) for signing, not client_secret (base64 pairing secret)
    client_sk = Keys.parse(k["client_nsec"])
    client_pk_hex = client_sk.public_key().to_hex()

    from dumclaw.config import Config

    config = Config.load()
    bunker_pk = config.get("signing.bunker_pubkey")
    bunker_secret = config.get("signing.bunker_secret")

    print(f"Client: {client_pk_hex[:16]}...")
    print(f"Bunker: {bunker_pk[:16]}...")

    for relay in RELAYS:
        try:
            async with websockets.connect(relay, ping_interval=None, open_timeout=5) as ws:
                await ws.send(
                    json.dumps(
                        [
                            "REQ",
                            "test",
                            {
                                "kinds": [24133],
                                "#p": [client_pk_hex],
                                "since": int(time.time()) - 60,
                            },
                        ]
                    )
                )
                await asyncio.sleep(0.3)

                params = [client_pk_hex, bunker_secret] if bunker_secret else [client_pk_hex]
                req = {"id": f"test_{int(time.time())}", "method": "connect", "params": params}
                enc = nip44_encrypt(
                    client_sk.secret_key(),
                    PublicKey.parse(bunker_pk),
                    json.dumps(req),
                    Nip44Version.V2,
                )
                ev = (
                    EventBuilder(Kind(24133), enc)
                    .tags([Tag.parse(["p", bunker_pk])])
                    .build(client_sk.public_key())
                    .sign_with_keys(client_sk)
                )
                await ws.send(json.dumps(["EVENT", json.loads(ev.as_json())]))

                for i in range(8):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=1)
                        if msg.startswith('["EVENT"'):
                            d = json.loads(msg)
                            if d[2]["pubkey"] == bunker_pk:
                                dec = nip44_decrypt(
                                    client_sk.secret_key(),
                                    PublicKey.parse(bunker_pk),
                                    d[2]["content"],
                                )
                                print(f"{relay}: {dec}")
                                if "ack" in dec:
                                    print("=== CONNECTED ===")
                                    return True
                    except asyncio.TimeoutError:
                        pass
        except Exception as e:
            print(f"{relay}: Error - {e}")
    return False


async def test_set_admin():
    """Test Amber-approved admin setting."""
    with open("/home/lfg/.dumclaw/client_keys.json") as f:
        k = json.load(f)
    # Use client_nsec (hex) for signing, not client_secret (base64 pairing secret)
    client_sk = Keys.parse(k["client_nsec"])
    client_pk_hex = client_sk.public_key().to_hex()

    from dumclaw.config import Config

    config = Config.load()
    bunker_pk = config.get("signing.bunker_pubkey")
    bunker_secret = config.get("signing.bunker_secret")

    admin_npub = "npub1a5ve7g6q34lepmrns7c6jcrat93w4cd6lzayy89cvjsfzzwnyc4s6a66d8"

    for relay in RELAYS:
        try:
            async with websockets.connect(relay, ping_interval=None, open_timeout=5) as ws:
                await ws.send(
                    json.dumps(
                        [
                            "REQ",
                            "sa",
                            {
                                "kinds": [24133],
                                "#p": [client_pk_hex],
                                "since": int(time.time()) - 60,
                            },
                        ]
                    )
                )
                await asyncio.sleep(0.3)

                event_data = {
                    "kind": 0,
                    "content": json.dumps({"admin": admin_npub}),
                    "tags": [["admin", admin_npub]],
                    "created_at": int(time.time()),
                }
                req = {"id": "sa", "method": "sign_event", "params": [json.dumps(event_data)]}
                enc = nip44_encrypt(
                    client_sk.secret_key(),
                    PublicKey.parse(bunker_pk),
                    json.dumps(req),
                    Nip44Version.V2,
                )
                ev = (
                    EventBuilder(Kind(24133), enc)
                    .tags([Tag.parse(["p", bunker_pk])])
                    .build(client_sk.public_key())
                    .sign_with_keys(client_sk)
                )
                await ws.send(json.dumps(["EVENT", json.loads(ev.as_json())]))

                print(f"\n=== Testing set_admin on {relay} ===")
                print(f"Requesting Amber signature for admin: {admin_npub[:30]}...")
                print("Check Amber to approve!")

                for i in range(30):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=1)
                        if msg.startswith('["EVENT"'):
                            d = json.loads(msg)
                            if d[2]["pubkey"] == bunker_pk:
                                dec = nip44_decrypt(
                                    client_sk.secret_key(),
                                    PublicKey.parse(bunker_pk),
                                    d[2]["content"],
                                )
                                resp = json.loads(dec)
                                if resp.get("result"):
                                    signed = json.loads(resp["result"])
                                    print("=== SIGNED EVENT RECEIVED ===")
                                    print(f"Content: {signed.get('content')}")

                                    tags = signed.get("tags", [])
                                    for tag in tags:
                                        if tag[0] == "admin" and len(tag) > 1:
                                            approved_admin = tag[1]
                                            print(f"Extracted admin: {approved_admin}")

                                            from dumclaw.config import Config

                                            c = Config.load()
                                            c.set("security.admin_npub", approved_admin)
                                            c.save()
                                            print("SAVED TO CONFIG!")
                                            return True
                                elif resp.get("error"):
                                    print(f"Error: {resp['error']}")
                    except asyncio.TimeoutError:
                        if i % 5 == 0:
                            print(f"Waiting... {i}/30")
        except Exception as e:
            print(f"{relay}: Error - {e}")
    return False


async def test_get_public_key():
    """Test getting public key from bunker."""
    with open("/home/lfg/.dumclaw/client_keys.json") as f:
        k = json.load(f)
    client_sk = Keys.parse(k["client_nsec"])
    client_pk_hex = client_sk.public_key().to_hex()

    for relay in RELAYS:
        try:
            async with websockets.connect(relay, ping_interval=None, open_timeout=5) as ws:
                await ws.send(
                    json.dumps(
                        [
                            "REQ",
                            "gpk",
                            {
                                "kinds": [24133],
                                "#p": [client_pk_hex],
                                "since": int(time.time()) - 30,
                            },
                        ]
                    )
                )
                await asyncio.sleep(0.3)

                req = {"id": "gpk", "method": "get_public_key", "params": []}
                enc = nip44_encrypt(
                    client_sk.secret_key(),
                    PublicKey.parse(bunker_pk),
                    json.dumps(req),
                    Nip44Version.V2,
                )
                ev = (
                    EventBuilder(Kind(24133), enc)
                    .tags([Tag.parse(["p", bunker_pk])])
                    .build(client_sk.public_key())
                    .sign_with_keys(client_sk)
                )
                await ws.send(json.dumps(["EVENT", json.loads(ev.as_json())]))

                for i in range(8):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=1)
                        if msg.startswith('["EVENT"'):
                            d = json.loads(msg)
                            if d[2]["pubkey"] == bunker_pk:
                                dec = nip44_decrypt(
                                    client_sk.secret_key(),
                                    PublicKey.parse(bunker_pk),
                                    d[2]["content"],
                                )
                                result = json.loads(dec)
                                if result.get("result"):
                                    print(f"\n=== PUBLIC KEY: {result['result']} ===")
                                    return result["result"]
                    except asyncio.TimeoutError:
                        pass
        except Exception as e:
            pass
    return None


if __name__ == "__main__":
    import sys

    test_type = sys.argv[1] if len(sys.argv) > 1 else "connection"

    if test_type == "admin":
        print("=== Testing Amber-Approved Admin Setting ===\n")
        asyncio.run(test_set_admin())
    else:
        print("=== Testing NIP-46 Bunker Connection ===\n")
        if asyncio.run(test_connection()):
            print("\n" + "=" * 50)
            asyncio.run(test_get_public_key())
        else:
            print("\nConnection failed")
