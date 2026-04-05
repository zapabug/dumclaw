#!/usr/bin/env python3
"""Dumclaw generates nostrconnect:// URI - bunker scans it"""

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

RELAYS = ["wss://relay.nip46.com", "wss://relay.primal.net"]


async def main():
    # Dumclaw generates ephemeral client keys
    client = Keys.generate()
    client_pk = client.public_key().to_hex()
    client_sk = client.secret_key()
    print(f"Dumclaw generated client pubkey: {client_pk}")

    # Build nostrconnect:// URI for bunker to scan
    relay_params = "&".join([f"relay={r}" for r in RELAYS])
    nostrconnect_uri = f"nostrconnect://{client_pk}?{relay_params}&secret=connect&name=Dumclaw"
    print(f"\n=== QR CODE / NOSTRCONNECT URI ===")
    print(f"nostrconnect://{client_pk}?{relay_params}&secret=connect&name=Dumclaw")
    print(f"\n=== BUNKER: Scan this! ===\n")

    # Wait for bunker to connect and approve
    print("Waiting for bunker to scan and approve...")

    for relay in RELAYS:
        print(f"\n--- Relay: {relay} ---")
        try:
            async with websockets.connect(relay, ping_interval=None, open_timeout=10) as ws:
                # Subscribe to events tagged TO our client key
                await ws.send(
                    json.dumps(
                        [
                            "REQ",
                            "dumclaw",
                            {"kinds": [24133], "#p": [client_pk], "since": int(time.time()) - 30},
                        ]
                    )
                )
                await asyncio.sleep(0.3)

                print("Subscribed. Waiting for bunker response...")

                for i in range(30):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=2)
                        data = json.loads(msg)
                        print(f"Got: {data[0]}")

                        if data[0] == "EVENT":
                            event_pk = data[2].get("pubkey", "")
                            content = data[2].get("content", "")
                            print(f"From: {event_pk[:16]}...")

                            # Try to decrypt with client_sk + bunker_pk
                            bunker_pk = PublicKey.parse(event_pk)
                            try:
                                decrypted = nip44_decrypt(client_sk, bunker_pk, content)
                                resp = json.loads(decrypted)
                                print(f"Decrypted: {resp}")

                                if resp.get("result"):
                                    print(f"\n*** SUCCESS! Result: {resp['result']} ***")
                                    if resp["result"] == "ack":
                                        print("Connected! Now call get_public_key...")
                                        # TODO: Call get_public_key next
                                    sys.exit(0)
                            except Exception as e:
                                print(f"Decrypt failed: {e}")

                    except asyncio.TimeoutError:
                        if i % 5 == 0:
                            print(f"Waiting... {i}/30")
        except Exception as e:
            print(f"Relay error: {e}")

    print("\nNo response from bunker")
    sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
