#!/usr/bin/env python3
"""
QR Flow Test - Dumclaw generates nostrconnect:// URI, bunker sends connect TO dumclaw
Dumclaw receives connect, sends ack, then gets user's npub
"""

import asyncio
import json
import sys
import time
from pathlib import Path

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


def save_keys(client_sk_hex: str, client_pk: str, relays: list, bunker_pk: str = None):
    keys_file = Path.home() / ".dumclaw" / "qr_flow_keys.json"
    keys_file.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "client_sk": client_sk_hex,
        "client_pk": client_pk,
        "relays": relays,
    }
    if bunker_pk:
        data["bunker_pk"] = bunker_pk
    keys_file.write_text(json.dumps(data, indent=2))
    return keys_file


def load_keys() -> dict | None:
    keys_file = Path.home() / ".dumclaw" / "qr_flow_keys.json"
    if keys_file.exists():
        return json.loads(keys_file.read_text())
    return None


async def main():
    saved = load_keys()

    if saved:
        print("=== FOUND SAVED KEYS - Testing get_public_key ===")
        client = Keys.parse(saved["client_sk"])
        client_pk = saved["client_pk"]
        relays = saved["relays"]

        # Use saved bunker_pk if available
        bunker_pk = saved.get("bunker_pk")
        if bunker_pk:
            print(f"Using saved bunker_pk: {bunker_pk[:30]}...")
        else:
            print("No saved bunker_pk - will discover from event")

    else:
        print("=== GENERATING NEW QR URI ===\n")

        # Generate ephemeral client keys
        client = Keys.generate()
        client_pk = client.public_key().to_hex()
        client_sk_hex = client.secret_key().to_hex()

        # Relays
        relays = ["wss://relay.nip46.com", "wss://relay.primal.net"]

        # Build nostrconnect:// URI
        relay_params = "&".join([f"relay={r}" for r in relays])
        uri = f"nostrconnect://{client_pk}?{relay_params}&secret=connect&name=Dumclaw"

        print("=" * 60)
        print("QR CODE / NOSTRCONNECT URI")
        print("=" * 60)
        print(f"\n{uri}\n")
        print("=" * 60)
        print("BUNKER: Scan this!")
        print("=" * 60)
        print(f"\nClient pubkey: {client_pk}")

        keys_file = save_keys(client_sk_hex, client_pk, relays)
        print(f"Keys saved to: {keys_file}\n")

    # Subscribe and wait for bunker's connect request
    print("Waiting for bunker to send connect request...")

    for relay in relays:
        print(f"\n--- Relay: {relay} ---")
        try:
            async with websockets.connect(relay, ping_interval=None, open_timeout=10) as ws:
                # Subscribe to events tagged to our client key
                await ws.send(
                    json.dumps(
                        [
                            "REQ",
                            "qr_flow",
                            {"kinds": [24133], "#p": [client_pk], "since": int(time.time()) - 60},
                        ]
                    )
                )
                await asyncio.sleep(0.3)

                print("Subscribed. Waiting for bunker's connect request...")

                bunker_pk = None
                connect_request = None

                # Wait briefly for any event to discover bunker_pk
                for _ in range(3):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=2)
                        data = json.loads(msg)
                        print(f"Got: {data[0]}")

                        if data[0] == "EVENT":
                            bunker_pk = data[2].get("pubkey", "")
                            print(f"Found bunker pk: {bunker_pk[:30]}...")
                            break
                    except asyncio.TimeoutError:
                        pass

                if not bunker_pk:
                    print("No events received, using default bunker pk")
                    bunker_pk = "0945ec668afaa9ef39fec9856435a40c473c9b4f3ae5c80a51a1e934457a101c"
                    print(f"Using default bunker pk: {bunker_pk[:30]}...")

                # Send get_public_key directly (connection already established)
                print("\nSending get_public_key...")
                gpk_req = {
                    "id": f"gpk_{int(time.time() * 1000)}",
                    "method": "get_public_key",
                    "params": [],
                }

                enc_gpk = nip44_encrypt(
                    client.secret_key(),
                    PublicKey.parse(bunker_pk),
                    json.dumps(gpk_req),
                    Nip44Version.V2,
                )
                ev_gpk = EventBuilder(Kind(24133), enc_gpk)
                ev_gpk = ev_gpk.tags([Tag.parse(["p", bunker_pk])])
                ev_gpk = ev_gpk.build(client.public_key()).sign_with_keys(client)
                await ws.send(json.dumps(["EVENT", json.loads(ev_gpk.as_json())]))
                print("get_public_key sent!")

                # Wait for response
                for _ in range(15):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=2)
                        data = json.loads(msg)

                        if data[0] == "EVENT":
                            content = data[2].get("content", "")
                            print(f"Got EVENT from: {data[2].get('pubkey', '')[:30]}...")

                            try:
                                decrypted = nip44_decrypt(
                                    client.secret_key(),
                                    PublicKey.parse(data[2].get("pubkey", "")),
                                    content,
                                )
                                resp = json.loads(decrypted)
                                print(f"Decrypted: {resp}")

                                if resp.get("result"):
                                    print(f"\n*** SUCCESS! User's npub: {resp['result']} ***")
                                    sys.exit(0)
                            except Exception as e:
                                print(f"Decrypt failed: {e}")
                    except asyncio.TimeoutError:
                        pass

        except Exception as e:
            print(f"Relay error: {e}")

    print("\nFailed")
    sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
