#!/usr/bin/env python3
"""
Test NIP-46 bunker connection using real config values.
Loads bunker_pubkey, client_secret, client_nsec, and relays from config.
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


def load_keys() -> dict | None:
    """Load keys from file"""
    keys_file = Path.home() / ".dumclaw" / "bunker_test_keys.json"
    if keys_file.exists():
        return json.loads(keys_file.read_text())
    return None


def save_keys(client_sk_hex: str, client_pk: str, bunker_pubkey: str, secret: str, relays: list):
    """Save keys to file"""
    keys_file = Path.home() / ".dumclaw" / "bunker_test_keys.json"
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


async def connect_and_get_npub(client, bunker_pubkey, secret, relays):
    """Send connect and get_public_key, return user's npub"""
    client_pk = client.public_key().to_hex()
    client_sk = client.secret_key()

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
                            "test",
                            {"kinds": [24133], "#p": [client_pk], "since": int(time.time()) - 30},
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
                ev = EventBuilder(Kind(24133), enc)
                ev = ev.tags([Tag.parse(["p", bunker_pubkey])])
                ev = ev.build(client.public_key()).sign_with_keys(client)
                await ws.send(json.dumps(["EVENT", json.loads(ev.as_json())]))
                print(f"{relay}: Connect sent...")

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
    print("=" * 60)
    print("NIP-46 Bunker Connection Test (Real Config)")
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

    saved = load_keys()

    if saved and saved.get("bunker_pubkey") == bunker_pubkey:
        print("\n=== FOUND SAVED KEYS - Testing reconnection ===")
        client = Keys.parse(saved["client_sk"])
        client_pk = client.public_key().to_hex()
        print(f"Loaded client pk: {client_pk}")

        npub = await connect_and_get_npub(client, bunker_pubkey, client_secret, relays)
        if npub:
            print(f"\n*** RECONNECTION SUCCESS! User's npub: {npub} ***")
            sys.exit(0)
        else:
            print("Reconnection failed, trying fresh keys...")

    if not client_nsec:
        print("\n=== NO SAVED KEYS - Generating fresh client keys ===")
        client = Keys.generate()
        client_sk_hex = client.secret_key().to_hex()
        client_pk = client.public_key().to_hex()
        print(f"Generated client pubkey: {client_pk}")
    else:
        print("\n=== Using client_nsec from config ===")
        client = Keys.parse(client_nsec)
        client_sk_hex = client_nsec
        client_pk = client.public_key().to_hex()
        print(f"Client pubkey from config: {client_pk}")

    keys_file = save_keys(client_sk_hex, client_pk, bunker_pubkey, client_secret, relays)

    npub = await connect_and_get_npub(client, bunker_pubkey, client_secret, relays)

    if npub:
        print(f"\n*** SUCCESS! User's npub: {npub} ***")
        print(f"Keys saved to: {keys_file}")
    else:
        print("\nFailed to connect")


if __name__ == "__main__":
    asyncio.run(main())
