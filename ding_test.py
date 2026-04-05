#!/usr/bin/env python3
"""
Quick NIP-46 Bunker Test - Amber Approval Flow

Usage: python ding_test.py
"""

import asyncio
import json
import time
import websockets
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


def get_bunker_pk():
    from dumclaw.config import Config

    return Config.load().get("signing.bunker_pubkey")


BUNKER_PK = get_bunker_pk() or "0945ec668afaa9ef39fec9856435a40c473c9b4f3ae5c80a51a1e934457a101c"
RELAYS = ["wss://relay.primal.net", "wss://theforest.nostr1.com", "wss://nostr.oxtr.dev"]

ADMIN_NPUB = "npub1a5ve7g6q34lepmrns7c6jcrat93w4cd6lzayy89cvjsfzzwnyc4s6a66d8"


def get_client_keys():
    with open("/home/lfg/.dumclaw/client_keys.json") as f:
        data = json.load(f)
        # Use client_nsec (hex) for signing, not client_secret (base64 pairing secret)
        if "client_nsec" in data:
            data["client_secret"] = data["client_nsec"]
        return data


def get_bunker_secret():
    from dumclaw.config import Config

    return Config.load().get("signing.bunker_secret") or Config.load().get("signing.client_secret")


async def test_amber_flow():
    k = get_client_keys()
    client_sk = Keys.parse(k["client_secret"])
    client_pk_hex = client_sk.public_key().to_hex()
    bunker_secret = get_bunker_secret()

    print(f"Client: {client_pk_hex[:16]}...")
    print(f"Bunker: {BUNKER_PK[:16]}...")
    print(f"Secret: {'yes' if bunker_secret else 'NO'}")

    for relay in RELAYS:
        print(f"\nTrying {relay}...")
        try:
            async with websockets.connect(relay, ping_interval=None, open_timeout=5) as ws:
                # Subscribe first
                await ws.send(
                    json.dumps(
                        [
                            "REQ",
                            "ding",
                            {
                                "kinds": [24133],
                                "#p": [client_pk_hex],
                                "since": int(time.time()) - 60,
                            },
                        ]
                    )
                )
                await asyncio.sleep(0.3)

                # Connect - params: [pubkey, secret, perms]
                params = (
                    [
                        client_pk_hex,
                        bunker_secret,
                        "get_public_key,sign_event,nip44_encrypt,nip44_decrypt",
                    ]
                    if bunker_secret
                    else [
                        client_pk_hex,
                        "Dumclaw Test",
                        "get_public_key,sign_event,nip44_encrypt,nip44_decrypt",
                    ]
                )
                req = {"id": f"ding_{int(time.time())}", "method": "connect", "params": params}
                # For initial connect, encrypt to CLIENT's pubkey
                # Bunker extracts client pubkey from event.pubkey to decrypt
                enc = nip44_encrypt(
                    client_sk.secret_key(),
                    client_sk.public_key(),
                    json.dumps(req),
                    Nip44Version.V2,
                )
                ev = (
                    EventBuilder(Kind(24133), enc)
                    .build(client_sk.public_key())
                    .sign_with_keys(client_sk)
                )
                event_json = json.loads(ev.as_json())
                print(
                    f"DEBUG: Event pubkey={event_json['pubkey'][:16]}... kind={event_json['kind']}"
                )
                print(f"DEBUG: Event content (first 80 chars): {event_json['content'][:80]}...")
                await ws.send(json.dumps(["EVENT", event_json]))

                # Wait for ack
                ack = False
                for i in range(5):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=2)
                        if msg.startswith('["EVENT"'):
                            d = json.loads(msg)
                            if d[2]["pubkey"] == BUNKER_PK:
                                # Bunker encrypts TO us using our client pubkey
                                dec = nip44_decrypt(
                                    client_sk.secret_key(),
                                    client_sk.public_key(),
                                    d[2]["content"],
                                )
                                print(f"  Decrypted: {dec}")
                                if "ack" in dec:
                                    print("  === CONNECTED ===")
                                    ack = True
                                    break
                    except asyncio.TimeoutError:
                        pass

                if not ack:
                    continue

                # Fresh subscription for sign_event response
                await ws.send(json.dumps(["CLOSE", "ding"]))
                await asyncio.sleep(0.2)
                await ws.send(
                    json.dumps(
                        [
                            "REQ",
                            "sign",
                            {
                                "kinds": [24133],
                                "#p": [client_pk_hex],
                                "since": int(time.time()) - 5,
                            },
                        ]
                    )
                )
                await asyncio.sleep(0.3)

                # Send sign_event
                print("Sending sign_event...")
                event_data = {
                    "kind": 0,
                    "content": json.dumps({"admin": ADMIN_NPUB}),
                    "tags": [["admin", ADMIN_NPUB]],
                    "created_at": int(time.time()),
                }
                req = {"id": "sign1", "method": "sign_event", "params": [json.dumps(event_data)]}
                enc = nip44_encrypt(
                    client_sk.secret_key(),
                    PublicKey.parse(BUNKER_PK),
                    json.dumps(req),
                    Nip44Version.V2,
                )
                ev = (
                    EventBuilder(Kind(24133), enc)
                    .tags([Tag.parse(["p", BUNKER_PK])])
                    .build(client_sk.public_key())
                    .sign_with_keys(client_sk)
                )
                await ws.send(json.dumps(["EVENT", json.loads(ev.as_json())]))
                print("Waiting for Amber approval...")

                for i in range(10):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=1)
                        if msg.startswith('["EVENT"'):
                            d = json.loads(msg)
                            if d[2]["pubkey"] == BUNKER_PK:
                                # Bunker encrypts TO us using our client pubkey
                                dec = nip44_decrypt(
                                    client_sk.secret_key(),
                                    client_sk.public_key(),
                                    d[2]["content"],
                                )
                                print(f"  Response: {dec}")
                                resp = json.loads(dec)
                                if resp.get("result"):
                                    try:
                                        signed = json.loads(resp["result"])
                                        print(f"  Signed: {signed}")
                                        for tag in signed.get("tags", []):
                                            if tag[0] == "admin":
                                                print(f"=== AMBER APPROVED: {tag[1]} ===")
                                                return True
                                    except json.JSONDecodeError:
                                        print(f"  Result not JSON: {resp['result']}")
                                elif resp.get("error"):
                                    print(f"  Error: {resp['error']}")
                    except asyncio.TimeoutError:
                        print(f"  Waiting... {i}/10")

        except Exception as e:
            print(f"  Error: {e}")

    return False


if __name__ == "__main__":
    result = asyncio.run(test_amber_flow())
    print(f"\n{'SUCCESS' if result else 'FAILED'}")
