#!/usr/bin/env python3
"""
Option 2: Generate independent random client keypair with KEY PERSISTENCE
Tests persistent connection by saving/loading generated keys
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


def save_keys(client_sk_hex: str, client_pk: str, bunker_pubkey: str, secret: str, relays: list):
    """Save keys to file for persistence"""
    keys_file = Path.home() / ".dumclaw" / "option2_client_keys.json"
    keys_file.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "client_sk": client_sk_hex,
        "client_pk": client_pk,
        "bunker_pubkey": bunker_pubkey,
        "secret": secret,
        "relays": relays,
    }
    keys_file.write_text(json.dumps(data, indent=2))
    print(f"Keys saved to {keys_file}")
    return keys_file


def load_keys() -> dict | None:
    """Load keys from file"""
    keys_file = Path.home() / ".dumclaw" / "option2_client_keys.json"
    if keys_file.exists():
        return json.loads(keys_file.read_text())
    return None


async def connect_and_get_npub(client, bunker_pubkey, secret, relays):
    """Send connect and get_public_key, return user's npub"""
    client_pk = client.public_key().to_hex()
    client_sk = client.secret_key()

    # Connect request
    connect_req = {
        "id": f"conn_{int(time.time() * 1000)}",
        "method": "connect",
        "params": [client_pk, secret, "get_public_key,sign_event,nip44_encrypt,nip44_decrypt"],
    }

    for relay in relays:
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

                # Send connect
                enc = nip44_encrypt(
                    client_sk,
                    PublicKey.parse(bunker_pubkey),
                    json.dumps(connect_req),
                    Nip44Version.V2,
                )
                ev = EventBuilder(Kind(24133), enc)
                ev = ev.tags([Tag.parse(["p", bunker_pubkey])])
                ev = ev.build(client.public_key()).sign_with_keys(client)
                await ws.send(json.dumps(["EVENT", json.loads(ev.as_json())]))
                print(f"{relay}: Connect sent...")

                # Wait for ack
                for _ in range(10):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=1)
                        data = json.loads(msg)
                        if data[0] == "EVENT" and data[2]["pubkey"] == bunker_pubkey:
                            dec = nip44_decrypt(
                                client_sk, PublicKey.parse(bunker_pubkey), data[2]["content"]
                            )
                            resp = json.loads(dec)
                            print(f"{relay}: Connect response: {resp}")
                            if resp.get("result") != "ack":
                                continue
                            break
                    except asyncio.TimeoutError:
                        pass
                else:
                    continue

                # Send get_public_key
                gpk_req = {
                    "id": f"gpk_{int(time.time() * 1000)}",
                    "method": "get_public_key",
                    "params": [],
                }

                enc = nip44_encrypt(
                    client_sk, PublicKey.parse(bunker_pubkey), json.dumps(gpk_req), Nip44Version.V2
                )
                ev = EventBuilder(Kind(24133), enc)
                ev = ev.tags([Tag.parse(["p", bunker_pubkey])])
                ev = ev.build(client.public_key()).sign_with_keys(client)
                await ws.send(json.dumps(["EVENT", json.loads(ev.as_json())]))
                print(f"{relay}: get_public_key sent...")

                # Wait for response
                for _ in range(15):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=1)
                        data = json.loads(msg)
                        if data[0] == "EVENT" and data[2]["pubkey"] == bunker_pubkey:
                            dec = nip44_decrypt(
                                client_sk, PublicKey.parse(bunker_pubkey), data[2]["content"]
                            )
                            resp = json.loads(dec)
                            print(f"{relay}: get_public_key response: {resp}")
                            if resp.get("result"):
                                return resp["result"]
                    except asyncio.TimeoutError:
                        pass

        except Exception as e:
            print(f"{relay}: Error - {e}")
    return None


async def main():
    fresh_uri = "bunker://d2003fd2fce38b84416896ba9a0da67b20df9ae7a953cc0f978515032eb50189?relay=wss://relay.primal.net/&relay=wss://relay.nip46.com/&relay=wss://relay.nsec.app/&relay=wss://theforest.nostr1.com/&secret=f1c5d6d5-18cc-4add-8699-f507da15d2b1"

    bunker_pubkey, relays, secret = parse_uri(fresh_uri)
    print("=" * 60)
    print("OPTION 2: Independent random keys with PERSISTENCE")
    print("=" * 60)

    # Check if we have saved keys
    saved = load_keys()

    if saved:
        print("\n=== FOUND SAVED KEYS - Testing reconnection ===")
        client = Keys.parse(saved["client_sk"])
        client_pk = client.public_key().to_hex()
        print(f"Loaded client pk: {client_pk}")
        print(f"Expected bunker: {saved['bunker_pubkey'][:30]}...")
        print(f"This run's bunker: {bunker_pubkey[:30]}...")

        if saved["bunker_pubkey"] != bunker_pubkey:
            print("WARNING: Different bunker pubkey! Generating fresh keys...")

        npub = await connect_and_get_npub(client, bunker_pubkey, secret, relays)
        if npub:
            print(f"\n*** RECONNECTION SUCCESS! User's npub: {npub} ***")
            sys.exit(0)
        else:
            print("Reconnection failed, trying fresh keys...")

    print("\n=== NO SAVED KEYS - First connection ===")
    print(f"Bunker pubkey: {bunker_pubkey}")
    print(f"Secret: {secret}")

    # Generate fresh random client keys
    client = Keys.generate()
    client_pk = client.public_key().to_hex()
    client_sk_hex = client.secret_key().to_hex()
    print(f"\nGenerated client pubkey: {client_pk}")
    print(f"(Random keys - NOT derived from bunker info)")

    # Save keys for persistence
    keys_file = save_keys(client_sk_hex, client_pk, bunker_pubkey, secret, relays)

    # Connect and get npub
    npub = await connect_and_get_npub(client, bunker_pubkey, secret, relays)

    if npub:
        print(f"\n*** SUCCESS! User's npub: {npub} ***")
        print(f"\nKeys saved to: {keys_file}")
        print("To test reconnection, run this script again with the SAME bunker URI")
    else:
        print("\nFailed to connect")


if __name__ == "__main__":
    asyncio.run(main())
