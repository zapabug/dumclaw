#!/usr/bin/env python3
"""
Test NIP-46 bunker - SINGLE sign_event action that triggers APPROVE or DENY.
Session is already established by secret in config - just send ONE action.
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


async def test_single_sign_event(client, bunker_pubkey, secret, relays):
    """Send SINGLE sign_event action - triggers approve/deny prompt."""
    client_pk = client.public_key().to_hex()
    client_sk = client.secret_key()

    for relay in relays:
        try:
            async with websockets.connect(relay, ping_interval=None, open_timeout=10) as ws:
                # Set up subscription to receive bunker responses
                await ws.send(
                    json.dumps(
                        [
                            "REQ",
                            "single_sign",
                            {
                                "kinds": [NIP46_KIND],
                                "#p": [client_pk],
                                "since": int(time.time()) - 60,
                            },
                        ]
                    )
                )
                await asyncio.sleep(0.3)

                # Connect with secret (session already established, but need to reconnect)
                connect_req = {
                    "id": f"conn_{int(time.time() * 1000)}",
                    "method": "connect",
                    "params": [
                        client_pk,
                        secret,
                        "get_public_key,sign_event,nip44_encrypt,nip44_decrypt",
                    ],
                }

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
                print(f"{relay}: Connect sent...")

                # Wait for connect ack
                for _ in range(10):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=2)
                        data = json.loads(msg)
                        if data[0] == "EVENT" and data[2]["pubkey"] == bunker_pubkey:
                            dec = nip44_decrypt(
                                client_sk, PublicKey.parse(bunker_pubkey), data[2]["content"]
                            )
                            resp = json.loads(dec)
                            print(f"{relay}: Connect response: {resp}")
                            if resp.get("result") == "ack":
                                break
                    except asyncio.TimeoutError:
                        pass

                print("\n=== Sending SINGLE sign_event action ===")
                print("Check your phone - you should see APPROVE or DENY prompt!")
                print("Waiting for your decision...\n")

                # SINGLE action - this triggers approve/deny prompt
                event_data = {
                    "kind": 0,
                    "content": json.dumps(
                        {"name": "Test", "about": "Single metadata request test"}
                    ),
                    "created_at": int(time.time()),
                    "tags": [],
                }

                sign_req = {
                    "id": f"sign_{int(time.time() * 1000)}",
                    "method": "sign_event",
                    "params": [json.dumps(event_data)],
                }

                sign_request_id = sign_req["id"]  # Track this specific request ID

                enc = nip44_encrypt(
                    client_sk, PublicKey.parse(bunker_pubkey), json.dumps(sign_req), Nip44Version.V2
                )
                ev = EventBuilder(Kind(NIP46_KIND), enc)
                ev = ev.tags([Tag.parse(["p", bunker_pubkey])])
                ev = ev.build(client.public_key()).sign_with_keys(client)
                await ws.send(json.dumps(["EVENT", json.loads(ev.as_json())]))
                print(f"{relay}: sign_event sent - waiting...")

                # Wait for APPROVAL or DENIAL - MUST match request ID
                for _ in range(60):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=1)
                        data = json.loads(msg)
                        if data[0] == "EVENT" and data[2]["pubkey"] == bunker_pubkey:
                            dec = nip44_decrypt(
                                client_sk, PublicKey.parse(bunker_pubkey), data[2]["content"]
                            )
                            resp = json.loads(dec)
                            print(f"{relay}: Response: {resp}")

                            # CRITICAL: Only accept response if ID matches our request
                            resp_id = resp.get("id", "")
                            if resp_id != sign_request_id:
                                print(
                                    f"  -> Ignoring stale response (ID mismatch: {resp_id} != {sign_request_id})"
                                )
                                continue

                            # APPROVED - has result with signed event
                            if resp.get("result"):
                                return "approved"

                            # DENIED - has error
                            if resp.get("error"):
                                return "denied"

                    except asyncio.TimeoutError:
                        print(".", end="", flush=True)
                        continue

                return "timeout"

        except Exception as e:
            print(f"{relay}: Error - {e}")
    return "error"


async def main():
    print("=" * 60)
    print("Test: SINGLE sign_event Metadata Request")
    print("=" * 60)
    print("This sends ONE action - check your phone for APPROVE/DENY")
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

    client = Keys.parse(client_nsec) if client_nsec else Keys.generate()

    result = await test_single_sign_event(client, bunker_pubkey, client_secret, relays)

    if result == "approved":
        print("\n*** RESULT: APPROVED ***")
    elif result == "denied":
        print("\n*** RESULT: DENIED ***")
    elif result == "timeout":
        print("\n*** RESULT: TIMEOUT ***")
    else:
        print("\n*** RESULT: ERROR ***")


if __name__ == "__main__":
    asyncio.run(main())
