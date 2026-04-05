#!/usr/bin/env python3
"""
Option 2: Generate independent random client keypair
Standard NIP-46 approach - client generates own keys
"""

import asyncio
import json
import sys
import time

try:
    import websockets
except ImportError:
    print("pip install websockets")
    sys.exit(1)

try:
    from nostr_sdk import (
        Keys,
        EventBuilder,
        Kind,
        nip44_encrypt,
        nip44_decrypt,
        Nip44Version,
        PublicKey,
        Tag,
    )
except ImportError:
    print("pip install nostr-sdk")
    sys.exit(1)


def parse_uri(uri):
    if uri.startswith("bunker://"):
        uri = uri[9:]
    parts = uri.split("?")
    bunker_pubkey = parts[0]
    relays = []
    secret = ""
    if len(parts) > 1:
        for p in parts[1].split("&"):
            if "=" in p:
                k, v = p.split("=", 1)
                if k.lower() == "relay":
                    relays.append(v.rstrip("/"))
                elif k.lower() == "secret":
                    secret = v
    return bunker_pubkey, relays, secret


async def main():
    # Fresh URI #2 for Option 2
    uri = "bunker://d2003fd2fce38b84416896ba9a0da67b20df9ae7a953cc0f978515032eb50189?relay=wss://relay.primal.net/&relay=wss://relay.nip46.com/&relay=wss://relay.nsec.app/&relay=wss://theforest.nostr1.com/&secret=bec99f78-54fb-4e0c-9371-d433ac75fd09"

    bunker_pubkey, relays, secret = parse_uri(uri)
    print("=" * 60)
    print("OPTION 2: Independent random client keypair")
    print("=" * 60)
    print(f"Bunker pubkey: {bunker_pubkey}")
    print(f"Relays: {relays}")
    print(f"Secret: {secret}")

    # Option 2: Generate independent random client keys
    client = Keys.generate()  # Fresh random keys
    client_pk = client.public_key().to_hex()
    client_sk = client.secret_key()
    print(f"\nClient pubkey: {client_pk}")
    print(f"(Generated independently - NOT derived from bunker info)")

    # Build connect request
    req = {
        "id": f"opt2_{int(time.time() * 1000)}",
        "method": "connect",
        "params": [client_pk, secret, "get_public_key,sign_event,nip44_encrypt,nip44_decrypt"],
    }
    print(f"\nRequest: {json.dumps(req)}")

    # Encrypt to bunker
    encrypted = nip44_encrypt(
        client_sk, PublicKey.parse(bunker_pubkey), json.dumps(req), Nip44Version.V2
    )

    # Build event
    builder = EventBuilder(Kind(24133), encrypted)
    builder = builder.tags([Tag.parse(["p", bunker_pubkey])])
    event = builder.build(client.public_key()).sign_with_keys(client)
    event_json = json.loads(event.as_json())

    print("\nSending connect request...")

    for relay in relays:
        print(f"\n--- Relay: {relay} ---")
        try:
            async with websockets.connect(relay, ping_interval=None, open_timeout=10) as ws:
                await ws.send(
                    json.dumps(
                        [
                            "REQ",
                            "opt2",
                            {"kinds": [24133], "#p": [client_pk], "since": int(time.time()) - 30},
                        ]
                    )
                )
                await asyncio.sleep(0.3)

                await ws.send(json.dumps(["EVENT", event_json]))
                print("EVENT sent")

                for _ in range(20):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=1)
                        data = json.loads(msg)
                        print(f"Got: {data[0]}")

                        if data[0] == "EVENT" and data[2]["pubkey"] == bunker_pubkey:
                            content = data[2]["content"]
                            print(f"Content: {content[:60]}...")

                            # Try decrypting with client_sk + bunker_pubkey
                            try:
                                decrypted = nip44_decrypt(
                                    client_sk, PublicKey.parse(bunker_pubkey), content
                                )
                                resp = json.loads(decrypted)
                                print(f"Decrypted: {resp}")

                                if resp.get("result"):
                                    print(f"\n*** SUCCESS! Result: {resp['result']} ***")
                                    sys.exit(0)
                                elif resp.get("error"):
                                    print(f"\n*** ERROR: {resp['error']} ***")
                            except Exception as e:
                                print(f"Decrypt failed: {e}")
                    except asyncio.TimeoutError:
                        pass
        except Exception as e:
            print(f"Relay error: {e}")

    print("\nFailed - no response")
    sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
