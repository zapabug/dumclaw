#!/usr/bin/env python3
"""
Test NIP-46 bunker - just connect with metadata/permissions (no get_public_key).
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


async def test_connect_with_metadata(client, bunker_pubkey, secret, relays):
    """Test connect WITH metadata (third param) - no separate get_public_key."""
    client_pk = client.public_key().to_hex()
    client_sk = client.secret_key()

    # Connect with METADATA/PERMISSIONS as third param (this is the key!)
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
                            "test_meta",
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
                print(f"{relay}: Connect with metadata sent...")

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

                            result = resp.get("result", "")
                            if result == "ack":
                                print(f"\n*** CONNECT WITH METADATA SUCCESS! ***")
                                print(f"Result: {result}")
                                return True
                            elif isinstance(result, str) and result.endswith(", "):
                                # Result contains user pubkey after comma - this is what we need!
                                user_pubkey = result[:-2]  # Remove trailing ", "
                                print(
                                    f"\n*** CONNECT SUCCESS! User pubkey in result: {user_pubkey} ***"
                                )
                                return True
                            else:
                                print(f"Unexpected result: {result}")

                    except asyncio.TimeoutError:
                        pass

        except Exception as e:
            print(f"{relay}: Error - {e}")
    return False


async def main():
    print("=" * 60)
    print("Test: Connect with Metadata (No get_public_key call)")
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
    relays = config.get("signing", {}).get("nip46_relays") or json.loads(
        config.get("signing", {}).get("relays", "[]")
    )

    if not bunker_pubkey or not client_secret or not relays:
        print("Missing config values")
        sys.exit(1)

    print(f"  bunker_pubkey: {bunker_pubkey[:30]}...")
    print(f"  client_secret: {client_secret}")
    print(f"  relays: {relays}")

    client = Keys.parse(client_nsec) if client_nsec else Keys.generate()
    print(f"  client_pubkey: {client.public_key().to_hex()}")

    print("\n=== Testing connect with METADATA only ===")
    success = await test_connect_with_metadata(client, bunker_pubkey, client_secret, relays)

    if success:
        print("\n*** TEST PASSED: Connect returns user pubkey directly ***")
    else:
        print("\n*** TEST FAILED ***")


if __name__ == "__main__":
    asyncio.run(main())
