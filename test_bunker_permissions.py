#!/usr/bin/env python3
"""
Test NIP-46 bunker connection using real config values.
Tests with permission request (metadata) in connect params.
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


NIP46_KIND = 24133


def load_config():
    """Load config from ~/.config/dumclaw/config.toml"""
    config_path = Path.home() / ".config" / "dumclaw" / "config.toml"
    if not config_path.exists():
        config_path = Path.home() / ".dumclaw" / "config.toml"

    if not config_path.exists():
        print("Config file not found!")
        return None

    import tomli

    with open(config_path, "rb") as f:
        config = tomli.load(f)

    return config


async def connect_with_permissions(client, bunker_pubkey, secret, relays):
    """Connect to bunker WITH permission request (third param)."""
    client_pk = client.public_key().to_hex()
    client_sk = client.secret_key()

    # Connect request WITH permissions (third param - this triggers user dialog)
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
                            "test_perms",
                            {
                                "kinds": [NIP46_KIND],
                                "#p": [client_pk],
                                "since": int(time.time()) - 30,
                            },
                        ]
                    )
                )
                await asyncio.sleep(0.3)

                enc = nip44_encrypt(
                    client_sk,
                    PublicKey.parse(bunker_pubkey),
                    json.dumps(connect_req),
                    Nip44Version.V2,
                )
                ev = EventBuilder(Kind(NIP46_KIND), enc)
                ev = ev.tags([Tag.parse(["p", bunker_pubkey])])
                ev = ev.build(client.public_key()).sign_with_keys(client)
                await ws.send(json.dumps(["EVENT", json.loads(ev.as_json())]))
                print(f"{relay}: Connect with permissions sent...")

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

                # Now test get_public_key
                gpk_req = {
                    "id": f"gpk_{int(time.time() * 1000)}",
                    "method": "get_public_key",
                    "params": [],
                }

                enc = nip44_encrypt(
                    client_sk, PublicKey.parse(bunker_pubkey), json.dumps(gpk_req), Nip44Version.V2
                )
                ev = EventBuilder(Kind(NIP46_KIND), enc)
                ev = ev.tags([Tag.parse(["p", bunker_pubkey])])
                ev = ev.build(client.public_key()).sign_with_keys(client)
                await ws.send(json.dumps(["EVENT", json.loads(ev.as_json())]))
                print(f"{relay}: get_public_key sent...")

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
                                user_pubkey = resp["result"]
                                print(f"\n*** CONNECT SUCCESS! User's npub: {user_pubkey} ***\n")

                                # Now test sign_event (this should work WITH permissions!)
                                return await test_sign_event(
                                    client_sk, bunker_pubkey, user_pubkey, ws
                                )

                    except asyncio.TimeoutError:
                        pass

        except Exception as e:
            print(f"{relay}: Error - {e}")
    return None


async def test_sign_event(client_sk, bunker_pubkey, user_pubkey, ws):
    """Test sign_event after successful connection with permissions."""
    client = Keys.parse(client_sk.to_hex())

    # Create a simple kind 0 event (profile) to sign
    event_data = {
        "kind": 0,
        "content": json.dumps({"name": "Dumclaw Test"}),
        "created_at": int(time.time()),
        "tags": [],
    }

    sign_req = {
        "id": f"sign_{int(time.time() * 1000)}",
        "method": "sign_event",
        "params": [json.dumps(event_data)],
    }

    enc = nip44_encrypt(
        client_sk, PublicKey.parse(bunker_pubkey), json.dumps(sign_req), Nip44Version.V2
    )
    ev = EventBuilder(Kind(NIP46_KIND), enc)
    ev = ev.tags([Tag.parse(["p", bunker_pubkey])])
    ev = ev.build(client.public_key()).sign_with_keys(client)
    await ws.send(json.dumps(["EVENT", json.loads(ev.as_json())]))
    print(f"sign_event sent...")

    for _ in range(15):
        try:
            msg = await asyncio.wait_for(ws.recv(), timeout=1)
            data = json.loads(msg)
            if data[0] == "EVENT" and data[2]["pubkey"] == bunker_pubkey:
                dec = nip44_decrypt(client_sk, PublicKey.parse(bunker_pubkey), data[2]["content"])
                resp = json.loads(dec)
                print(f"sign_event response: {resp}")
                if resp.get("result"):
                    print(f"\n*** SIGN_EVENT SUCCESS! ***")
                    print(f"Signed event: {resp['result'][:100]}...")
                    return resp["result"]
                elif resp.get("error"):
                    print(f"\n*** SIGN_EVENT ERROR: {resp['error']} ***")
                    return None

        except asyncio.TimeoutError:
            pass

    print("\n*** SIGN_EVENT TIMEOUT ***")
    return None


async def main():
    print("=" * 60)
    print("NIP-46 Bunker Test (With Permission Request)")
    print("=" * 60)

    config = load_config()
    if not config:
        print("Failed to load config")
        sys.exit(1)

    bunker_pubkey = config.get("signing", {}).get("bunker_pubkey")
    client_secret = config.get("signing", {}).get("bunker_secret") or config.get("signing", {}).get(
        "client_secret"
    )
    client_nsec = config.get("signing", {}).get("client_nsec")
    relays = config.get("signing", {}).get("nip46_relays")

    if not bunker_pubkey or not client_secret:
        print("Missing bunker_pubkey or client_secret in config")
        sys.exit(1)

    if not relays:
        relays = config.get("signing", {}).get("relays")
        if isinstance(relays, str):
            relays = json.loads(relays)

    if not relays:
        print("No relays found in config")
        sys.exit(1)

    print(f"\nConfig values:")
    print(f"  bunker_pubkey: {bunker_pubkey[:30]}...")
    print(f"  client_secret: {client_secret}")
    print(f"  relays: {relays}")

    if not client_nsec:
        print("\nNo client_nsec in config - generating fresh keys...")
        client = Keys.generate()
    else:
        print("\nUsing client_nsec from config...")
        client = Keys.parse(client_nsec)

    client_pk = client.public_key().to_hex()
    print(f"Client pubkey: {client_pk}")

    print("\n=== Testing connect WITH permissions (third param) ===")
    result = await connect_with_permissions(client, bunker_pubkey, client_secret, relays)

    if result:
        print("\n*** FULL TEST PASSED! ***")
    else:
        print("\n*** TEST FAILED ***")


if __name__ == "__main__":
    asyncio.run(main())
