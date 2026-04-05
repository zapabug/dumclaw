#!/usr/bin/env python3
"""
Clean NIP-46 Bunker Connection Test

Usage:
    # Test from bunker URI (user's bunker)
    python bunker_test.py bunker://<bunker_pubkey>?relay=<relay>&secret=<secret>

    # Generate client URI (for QR scanning)
    python bunker_test.py --generate-uri

    # Test with generated keys
    python bunker_test.py --test-stored
"""

import asyncio
import json
import sys
import time
import base64
import os
from pathlib import Path

try:
    import websockets
except ImportError:
    print("ERROR: websockets not installed. Run: pip install websockets")
    sys.exit(1)

try:
    from nostr_sdk import (
        Keys,
        EventBuilder,
        Kind,
        nip44_encrypt,
        nip44_decrypt,
        Nip44Version,
    )
except ImportError:
    print("ERROR: nostr-sdk not installed. Run: pip install nostr-sdk")
    sys.exit(1)

# Default relays for client (nostrconnect:// flow)
DEFAULT_CLIENT_RELAYS = [
    "wss://relay.nip46.com",
    "wss://relay.primal.net",
    "wss://relay.snort.social",
]


def generate_ephemeral_uri(relays: list[str] | None = None, app_name: str = "Dumclaw") -> dict:
    """
    Generate a nostrconnect:// URI for QR scanning.

    This is what the client shows as QR code for bunker to scan.
    """
    # Generate ephemeral keys
    client_keys = Keys.generate()
    client_pk = client_keys.public_key().to_hex()
    client_sk = client_keys.secret_key().to_hex()

    # Generate random secret
    secret_bytes = os.urandom(16)
    secret = (
        base64.b64encode(secret_bytes).decode().replace("+", "-").replace("/", "_").replace("=", "")
    )

    # Use provided relays or defaults
    relay_list = relays or DEFAULT_CLIENT_RELAYS

    # Build URI
    relay_params = "&".join([f"relay={r}" for r in relay_list])
    uri = f"nostrconnect://{client_pk}?{relay_params}&secret={secret}&name={app_name}"

    # Save to file
    keys_file = Path.home() / ".dumclaw" / "bunker_test_keys.json"
    keys_file.parent.mkdir(parents=True, exist_ok=True)
    keys_data = {
        "uri": uri,
        "client_npub": client_pk,
        "client_nsec": client_sk,
        "secret": secret,
        "relays": relay_list,
        "mode": "nostrconnect",  # Client-initiated
    }
    keys_file.write_text(json.dumps(keys_data, indent=2))

    return keys_data


def parse_bunker_uri(uri: str) -> dict:
    """Parse bunker:// or nostrconnect:// URI."""
    is_nostrconnect = uri.startswith("nostrconnect://")

    if uri.startswith("bunker://"):
        uri = uri[9:]
    elif uri.startswith("nostrconnect://"):
        uri = uri[14:]

    parts = uri.split("?")
    pubkey = parts[0]

    relays = []
    secret = ""
    name = ""

    if len(parts) > 1:
        for param in parts[1].split("&"):
            if "=" in param:
                key, value = param.split("=", 1)
                if key == "relay":
                    relays.append(value.rstrip("/"))
                elif key == "secret":
                    secret = value
                elif key == "name":
                    name = value

    return {
        "bunker_pubkey": pubkey,
        "secret": secret,
        "relays": relays,
        "name": name,
        "mode": "nostrconnect" if is_nostrconnect else "bunker",
    }


async def connect_from_stored(timeout: int = 10) -> dict:
    """Test connection - skip connect, go straight to get_public_key."""
    keys_file = Path.home() / ".dumclaw" / "bunker_test_keys.json"

    if not keys_file.exists():
        return {"success": False, "error": "No stored keys found"}

    data = json.loads(keys_file.read_text())

    # Skip connect - go straight to get_public_key since connection is established
    return await get_public_key_via_stored(
        data.get("client_nsec", ""), data.get("relays", []), timeout
    )


async def get_public_key_via_stored(client_nsec: str, relays: list[str], timeout: int = 10) -> dict:
    """Skip connect, go straight to get_public_key since connection is established."""
    print(f"\n=== NIP-46 Get Public Key (Connection Already Established) ===")

    client_keys = Keys.parse(client_nsec)
    client_pk = client_keys.public_key().to_hex()
    client_sk = client_keys.secret_key()

    print(f"Client pubkey: {client_pk[:16]}...")
    print(f"Relays: {relays}")

    # Build get_public_key request
    request = {
        "id": f"gk_{int(time.time() * 1000)}",
        "method": "get_public_key",
        "params": [],
    }

    # Encrypt to ourselves
    encrypted = nip44_encrypt(
        client_sk,
        client_keys.public_key(),
        json.dumps(request),
        Nip44Version.V2,
    )

    # Build event
    builder = EventBuilder(Kind(24133), encrypted)
    built = builder.build(client_keys.public_key())
    event = built.sign_with_keys(client_keys)
    event_json = json.loads(event.as_json())

    print(f"\nRequest: {json.dumps(request)}")
    print(f"\nSending get_public_key request...")

    for relay in relays:
        print(f"\nTrying relay: {relay}")

        try:
            async with websockets.connect(relay, ping_interval=None) as ws:
                # Subscribe for responses
                since_time = int(time.time()) - 120
                sub_id = f"gk_{int(time.time())}"

                await ws.send(
                    json.dumps(
                        ["REQ", sub_id, {"kinds": [24133], "#p": [client_pk], "since": since_time}]
                    )
                )

                # Wait for EOSE
                for _ in range(5):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=1)
                        data = json.loads(msg)
                        if data[0] == "EOSE":
                            print(f"EOSE received")
                            break
                    except asyncio.TimeoutError:
                        continue

                # Send request
                await ws.send(json.dumps(["EVENT", event_json]))
                print(f"Request sent, waiting for response...")

                start = time.time()
                while time.time() - start < timeout:
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=5)
                        data = json.loads(msg)

                        if data[0] == "EVENT" and len(data) > 2:
                            event_pubkey = data[2].get("pubkey", "")
                            print(f"Event from: {event_pubkey[:16]}...")

                            # Try decrypt
                            try:
                                content = data[2].get("content", "")
                                decrypted = nip44_decrypt(
                                    client_sk, client_keys.public_key(), content
                                )
                                response = json.loads(decrypted)
                                print(f"Decrypted: {response}")

                                if response.get("result"):
                                    npub = response["result"]
                                    print(f"\n=== SUCCESS! Your npub: {npub} ===")
                                    return {
                                        "success": True,
                                        "npub": npub,
                                    }
                            except Exception as e:
                                print(f"Decrypt error: {e}")

                    except asyncio.TimeoutError:
                        continue

        except Exception as e:
            print(f"Relay error: {e}")
            continue

    return {"success": False, "error": "timeout"}


async def connect_via_nostrconnect(
    client_nsec: str, relays: list[str], secret: str, timeout: int = 10
) -> dict:
    """
    Connect using nostrconnect:// flow (client-initiated).

    We generated the URI, bunker scans it and connects to our relays.
    """
    print(f"\n=== NIP-46 Connect (nostrconnect:// - Client Initiated) ===")

    client_keys = Keys.parse(client_nsec)
    client_pk = client_keys.public_key().to_hex()
    client_sk = client_keys.secret_key()

    print(f"Client pubkey: {client_pk[:16]}...")
    print(f"Relays: {relays}")
    print(f"Secret: {secret[:16]}...")

    # Build connect request
    request = {
        "id": f"conn_{int(time.time() * 1000)}",
        "method": "connect",
        "params": [
            client_pk,  # Our pubkey (we're the "bunker" in this direction)
            secret,  # Secret
            "get_public_key,sign_event,nip44_encrypt,nip44_decrypt",
        ],
    }

    # Encrypt to ourselves (for now)
    encrypted = nip44_encrypt(
        client_sk,
        client_keys.public_key(),
        json.dumps(request),
        Nip44Version.V2,
    )

    # Build event
    builder = EventBuilder(Kind(24133), encrypted)
    event = builder.build(client_keys.public_key()).sign_with_keys(client_keys)
    event_json = json.loads(event.as_json())

    print(f"\nWaiting for bunker to connect and respond...")

    for relay in relays:
        print(f"\nTrying relay: {relay}")

        try:
            async with websockets.connect(relay, ping_interval=None) as ws:
                # Subscribe for responses - include events from 60s ago
                since_time = int(time.time()) - 60
                sub_id = f"nostr_{int(time.time())}"

                await ws.send(
                    json.dumps(
                        ["REQ", sub_id, {"kinds": [24133], "#p": [client_pk], "since": since_time}]
                    )
                )

                # Wait for EOSE
                for _ in range(5):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=1)
                        data = json.loads(msg)
                        if data[0] == "EOSE" and data[1] == sub_id:
                            print(f"EOSE received")
                            break
                    except asyncio.TimeoutError:
                        continue

                # Send connect request
                print(f"Sending connect request...")
                await ws.send(json.dumps(["EVENT", event_json]))
                print(f"Event sent, now listening for response...")

                # Wait for response
                print(f"Waiting for response (timeout: {timeout}s)...")
                start = time.time()
                events_seen = 0

                while time.time() - start < timeout:
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=5)
                        data = json.loads(msg)
                        events_seen += 1
                        print(f"DEBUG: [{events_seen}] Received {data[0]}")

                        if data[0] == "EVENT" and len(data) > 2:
                            event_from = data[2].get("pubkey", "unknown")[:16]
                            print(f"DEBUG: Event from {event_from}...")

                            # Try decrypt
                            try:
                                content = data[2].get("content", "")
                                decrypted = nip44_decrypt(
                                    client_sk, client_keys.public_key(), content
                                )
                                response = json.loads(decrypted)
                                print(f"Decrypted: {response}")

                                if response.get("result"):
                                    result = response["result"]
                                    if result == "ack" or (
                                        isinstance(result, str) and "," in result
                                    ):
                                        print(f"\n=== SUCCESS! Connected! ===")
                                        return {
                                            "success": True,
                                            "bunker_response": result,
                                        }
                            except Exception as e:
                                print(f"Decrypt error: {e}")

                        elif data[0] == "EOSE":
                            print(f"DEBUG: EOSE received")

                    except asyncio.TimeoutError:
                        elapsed = int(time.time() - start)
                        print(f"DEBUG: Timeout... ({elapsed}s elapsed, {events_seen} events)")
                        continue

        except Exception as e:
            print(f"Relay error: {e}")
            continue

    return {"success": False, "error": "timeout"}


async def connect_via_bunker_uri(
    bunker_pk: str, relays: list[str], secret: str, client_nsec: str, timeout: int = 10
) -> dict:
    """
    Connect using bunker:// flow (signer-initiated).

    User pastes their bunker URI, we connect to bunker's relays.
    """
    print(f"\n=== NIP-46 Connect (bunker:// - Signer Initiated) ===")

    print(f"Bunker pubkey: {bunker_pk[:16]}...")
    print(f"Relays: {relays}")
    print(f"Secret: {secret[:16] if secret else 'none'}...")

    # Generate client keys
    client_keys = Keys.generate()
    client_pk = client_keys.public_key().to_hex()
    client_sk = client_keys.secret_key()

    print(f"Client pubkey: {client_pk[:16]}...")

    # Build connect request
    request = {
        "id": f"conn_{int(time.time() * 1000)}",
        "method": "connect",
        "params": [
            bunker_pk,  # Bunker's pubkey
            secret,  # Secret from URI
            "get_public_key,sign_event,nip44_encrypt,nip44_decrypt",
        ],
    }

    # Encrypt to bunker (we encrypt using our key, bunker will decrypt with theirs)
    encrypted = nip44_encrypt(
        client_sk,
        client_keys.public_key(),
        json.dumps(request),
        Nip44Version.V2,
    )

    # Build event (no p-tag - we don't know bunker's pubkey yet)
    builder = EventBuilder(Kind(24133), encrypted)
    event = builder.build(client_keys.public_key()).sign_with_keys(client_keys)
    event_json = json.loads(event.as_json())

    print(f"\nWaiting for bunker response...")

    for relay in relays:
        print(f"\nTrying relay: {relay}")

        try:
            async with websockets.connect(relay, ping_interval=None) as ws:
                # Subscribe for responses
                since_time = int(time.time()) - 10
                sub_id = f"bun_{int(time.time())}"

                await ws.send(
                    json.dumps(
                        ["REQ", sub_id, {"kinds": [24133], "#p": [client_pk], "since": since_time}]
                    )
                )

                # Wait for EOSE
                for _ in range(5):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=1)
                        data = json.loads(msg)
                        if data[0] == "EOSE" and data[1] == sub_id:
                            print(f"EOSE received")
                            break
                    except asyncio.TimeoutError:
                        continue

                # Send connect request
                print(f"Sending connect request...")
                await ws.send(json.dumps(["EVENT", event_json]))

                # Wait for response
                start = time.time()
                while time.time() - start < timeout:
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=5)
                        data = json.loads(msg)

                        if data[0] == "EVENT" and len(data) > 2:
                            event_pubkey = data[2].get("pubkey", "")
                            print(f"Event from: {event_pubkey[:16]}...")

                            # Try decrypt with our key
                            try:
                                content = data[2].get("content", "")
                                decrypted = nip44_decrypt(
                                    client_sk, client_keys.public_key(), content
                                )
                                response = json.loads(decrypted)
                                print(f"Decrypted: {response}")

                                if response.get("result"):
                                    result = response["result"]
                                    if result == "ack" or (
                                        isinstance(result, str) and "," in result
                                    ):
                                        print(f"\n=== SUCCESS! Connected! ===")
                                        return {
                                            "success": True,
                                            "bunker_pubkey": event_pubkey,
                                            "bunker_response": result,
                                        }
                            except Exception as e:
                                print(f"Decrypt error: {e}")

                    except asyncio.TimeoutError:
                        continue

        except Exception as e:
            print(f"Relay error: {e}")
            continue

    return {"success": False, "error": "timeout"}


TIMEOUT = 10  # 10 second timeout


async def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    cmd = sys.argv[1]

    if cmd == "--generate-uri":
        # Generate ephemeral URI for QR scanning
        relays = DEFAULT_CLIENT_RELAYS.copy()
        data = generate_ephemeral_uri(relays)
        print(f"\n=== Generated Ephemeral Connection URI ===")
        print(f"\nURI (for QR code):")
        print(data["uri"])
        print(f"\nSaved to: ~/.dumclaw/bunker_test_keys.json")
        print(f"\nClient pubkey: {data['client_npub'][:16]}...")
        print(f"Secret: {data['secret'][:16]}...")
        print(f"Relays: {data['relays']}")

    elif cmd == "--test-stored":
        # Test with stored keys
        result = await connect_from_stored()
        print(f"\nResult: {json.dumps(result, indent=2)}")
        sys.exit(0 if result.get("success") else 1)

    elif cmd.startswith("bunker://") or cmd.startswith("nostrconnect://"):
        # Direct URI test
        parsed = parse_bunker_uri(cmd)

        if parsed["mode"] == "nostrconnect":
            result = await connect_via_nostrconnect(
                "",  # No stored nsec
                parsed["relays"],
                parsed["secret"],
                30,
            )
        else:
            result = await connect_via_bunker_uri(
                parsed["bunker_pubkey"],
                parsed["relays"],
                parsed["secret"],
                "",  # Generate new keys
                30,
            )

        print(f"\nResult: {json.dumps(result, indent=2)}")
        sys.exit(0 if result.get("success") else 1)

    else:
        print(f"Unknown command: {cmd}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
