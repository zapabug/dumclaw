#!/usr/bin/env python3
"""
Test QR Wizard - Verbose Bunker Connection Test

Handles both QR and Paste flow options:
- QR Flow: Generate nostrconnect:// URI, show QR, wait for bunker to connect
- Paste Flow: User pastes bunker:// URI directly, send connect request

Uses current relays from setup/flow.py:
- wss://relay.nip46.com
- wss://relay.primal.net
- wss://relay.snort.social

Timeout: 60 seconds

Permissions: get_public_key,sign_event,nip44_encrypt,nip44_decrypt

Verbose output at every step for debugging.
"""

import asyncio
import json
import secrets
import sys
import time
from pathlib import Path

try:
    import websockets
except ImportError:
    print("ERROR: pip install websockets")
    sys.exit(1)

try:
    from nostr_sdk import (
        EventBuilder,
        Keys,
        Kind,
        Nip44Version,
        PublicKey,
        Tag,
        nip44_decrypt,
        nip44_encrypt,
    )
except ImportError:
    print("ERROR: pip install nostr-sdk")
    sys.exit(1)

RELAYS = [
    "wss://relay.nip46.com",
    "wss://relay.primal.net",
    "wss://relay.snort.social",
]

PERMISSIONS = "get_public_key,sign_event,nip44_encrypt,nip44_decrypt"
TIMEOUT_SECONDS = 60


def print_banner():
    print("""
╔══════════════════════════════════════════════════════════╗
║                                                          ║
║     ██████╗ ██╗   ██╗███╗   ███╗ ██████╗██╗      █████╗ ██╗    ██╗║
║     ██╔══██╗██║   ██║████╗ ████║██╔════╝██║     ██╔══██╗██║    ██║║
║     ██████╔╝██║   ██║██╔████╔██║██║     ██║     ███████║██║ █╗ ██║║
║     ██╔═══╝ ██║   ██║██║╚██╔╝██║██║     ██║     ██╔══██║██║███╗██║║
║     ██║     ╚██████╔╝██║ ╚═╝ ██║╚██████╗███████╗██║  ██║╚███╔███╔╝║
║     ╚═╝      ╚═════╝ ╚═╝     ╚═╝ ╚═════╝╚══════╝╚═╝  ╚═╝ ╚══╝╚══╝ ║
║                                                          ║
║        TEST WIZARD - BUNKER CONNECTION TEST              ║
╚══════════════════════════════════════════════════════════╝
    """)


def select_flow():
    print("\n[1/4] Select Connection Flow:")
    print("  1. QR Flow - Generate QR code for Amber/Bunker to scan")
    print("  2. Paste Flow - Paste bunker:// URI directly")
    print()

    while True:
        choice = input("Select (1/2): ").strip()
        if choice in ["1", "2"]:
            return choice
        print("Please enter 1 or 2")


def generate_ephemeral_keys():
    print("\n[2/4] Generating ephemeral keys...")

    keys = Keys.generate()
    client_sk = keys.secret_key()
    client_pk = keys.public_key()

    print(f"  Client public key: {client_pk.to_hex()}")
    print(f"  Client secret key: {client_sk.to_hex()}")
    print("  (These are Dumclaw's ephemeral identity)")

    return keys, client_sk, client_pk


def create_uri_qr_flow(client_pk, relays):
    print("\n[3a/4] Creating QR connection URI...")

    secret = secrets.token_hex(16)
    relay_params = "&".join([f"relay={r}" for r in relays])
    uri = f"nostrconnect://{client_pk.to_hex()}?{relay_params}&secret={secret}&name=Dumclaw"

    print(f"  Secret: {secret}")
    print(f"  URI: {uri}")
    print(f"  Relays: {relays}")

    return uri, secret


def parse_paste_uri(uri):
    print("\n[3b/4] Parsing pasted URI...")

    if uri.startswith("bunker://"):
        uri = uri[9:]
    elif uri.startswith("nostrconnect://"):
        uri = uri[14:]

    parts = uri.split("?")
    bunker_pubkey = parts[0]

    relays = []
    secret = ""

    if len(parts) > 1:
        for param in parts[1].split("&"):
            if "=" in param:
                key, value = param.split("=", 1)
                if key == "relay":
                    relays.append(value.rstrip("/"))
                elif key == "secret":
                    secret = value  # Don't strip - secret may end with valid chars like "d"

    print(f"  Bunker pubkey: {bunker_pubkey}")
    print(f"  Secret: {secret}")
    print(f"  Relays: {relays}")

    return bunker_pubkey, relays, secret


async def wait_for_bunker_qr(client_sk, client_pk, relays, secret, timeout=60):
    print(f"\n[4/4] Waiting for bunker connection... (timeout: {timeout}s)")
    print("  Scan the QR code with your Bunker/Amber app")
    print("  Approve the connection request")
    print()

    client_pk_hex = client_pk.to_hex()
    start_time = time.time()

    async def try_relay(relay):
        print(f"  [Relay] Connecting to {relay}...")

        try:
            async with websockets.connect(relay, ping_interval=None, open_timeout=10) as ws:
                subscribe_req = [
                    "REQ",
                    f"qr_{relay.split('//')[1]}",
                    {
                        "kinds": [24133],
                        "#p": [client_pk_hex],
                        "since": int(time.time()) - 30,
                    },
                ]
                await ws.send(json.dumps(subscribe_req))
                print(f"  [Relay] Subscribed on {relay}")

                elapsed = 0
                while elapsed < timeout:
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=1)
                        data = json.loads(msg)

                        if data[0] == "EOSE":
                            print(f"  [Relay] EOSE on {relay}")
                            continue

                        if data[0] == "EVENT" and len(data) > 2:
                            event = data[2]
                            event_pubkey = event["pubkey"]
                            content = event["content"]

                            print(f"  [Event] Received EVENT from {event_pubkey[:16]}...")
                            print(f"  [Event] Content: {content[:80]}...")

                            try:
                                decrypted = nip44_decrypt(
                                    client_sk,
                                    PublicKey.parse(event_pubkey),
                                    content,
                                )
                                response = json.loads(decrypted)
                                print(f"  [Decrypt] Decrypted: {response}")

                                method = response.get("method", "")
                                result = response.get("result", "")

                                # Check for connect method (QR flow)
                                if method == "connect":
                                    params = response.get("params", [])
                                    provided_secret = params[1] if len(params) > 1 else ""

                                    print("  [Connect] Received connect request!")
                                    print(f"  [Connect] Secret match: {provided_secret == secret}")

                                    if provided_secret == secret:
                                        ack = {"id": response.get("id", ""), "result": "ack"}
                                        encrypted_ack = nip44_encrypt(
                                            client_sk,
                                            PublicKey.parse(event_pubkey),
                                            json.dumps(ack),
                                            Nip44Version.V2,
                                        )

                                        ack_builder = EventBuilder(Kind(24133), encrypted_ack)
                                        ack_builder = ack_builder.tags(
                                            [Tag.parse(["p", event_pubkey])]
                                        )
                                        ack_event = ack_builder.build(client_pk).sign_with_keys(
                                            keys
                                        )

                                        await ws.send(
                                            json.dumps(["EVENT", json.loads(ack_event.as_json())])
                                        )
                                        print("  [ACK] Sent ACK to bunker")

                                        return event_pubkey

                                # Check for result field (Paste flow style - result contains pubkey)
                                if result:
                                    print(f"  [Result] Got result: {result}")
                                    return event_pubkey

                            except Exception as e:
                                print(f"  [Decrypt] Failed: {e}")
                                continue

                    except TimeoutError:
                        elapsed = time.time() - start_time
                        remaining = timeout - elapsed
                        if int(remaining) % 10 == 0 and remaining > 0:
                            print(f"  [Wait] Still waiting... {int(remaining)}s remaining")
                        continue

                    except Exception as e:
                        print(f"  [Error] {relay}: {e}")
                        break

        except Exception as e:
            print(f"  [Relay] {relay} error: {e}")
            return None

    tasks = [asyncio.create_task(try_relay(r)) for r in relays]
    done, pending = await asyncio.wait(tasks, timeout=timeout, return_when=asyncio.ALL_COMPLETED)

    for task in done:
        result = task.result()
        if result:
            print(f"\n[SUCCESS] Connected to bunker: {result}")
            return result

    print(f"\n[TIMEOUT] No response from bunker after {timeout}s")
    return None


async def send_connect_request_paste(keys, client_sk, client_pk, bunker_pubkey, relays, secret):
    print("\n[4/4] Sending connect request to bunker...")

    req = {
        "id": f"paste_{int(time.time() * 1000)}",
        "method": "connect",
        "params": [client_pk.to_hex(), secret, PERMISSIONS],
    }
    print(f"  [Request] {req}")

    encrypted = nip44_encrypt(
        client_sk,
        PublicKey.parse(bunker_pubkey),
        json.dumps(req),
        Nip44Version.V2,
    )

    builder = EventBuilder(Kind(24133), encrypted)
    builder = builder.tags([Tag.parse(["p", bunker_pubkey])])
    event = builder.build(client_pk).sign_with_keys(keys)
    event_json = json.loads(event.as_json())

    for relay in relays:
        print(f"  [Relay] Connecting to {relay}...")
        try:
            async with websockets.connect(relay, ping_interval=None, open_timeout=10) as ws:
                # Subscribe FIRST - before sending event
                subscribe_req = [
                    "REQ",
                    f"paste_{int(time.time())}",
                    {
                        "kinds": [24133],
                        "#p": [client_pk.to_hex()],
                        "since": int(time.time()) - 30,
                    },
                ]
                await ws.send(json.dumps(subscribe_req))
                await asyncio.sleep(0.3)

                # Then send the connect request event
                await ws.send(json.dumps(["EVENT", event_json]))
                print(f"  [Sent] Connect request sent to {relay}")

                for _ in range(30):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=2)
                        data = json.loads(msg)

                        if data[0] == "EVENT" and data[2]["pubkey"] == bunker_pubkey:
                            content = data[2]["content"]
                            print(f"  [Response] Content: {content[:80]}...")

                            decrypted = nip44_decrypt(
                                client_sk,
                                PublicKey.parse(bunker_pubkey),
                                content,
                            )
                            response = json.loads(decrypted)
                            print(f"  [Decrypt] Response: {response}")

                            result = response.get("result", "")
                            if result:
                                print(f"\n[SUCCESS] Got result: {result}")
                                return bunker_pubkey

                    except TimeoutError:
                        continue

        except Exception as e:
            print(f"  [Error] {relay}: {e}")
            continue

    print("\n[FAILED] No response from bunker")
    return None


def save_config(client_sk, client_pk, bunker_pubkey, relays, secret):
    print("\n[5/5] Saving configuration...")

    config_dir = Path.home() / ".dumclaw"
    config_dir.mkdir(parents=True, exist_ok=True)

    config_content = f"""# Dumclaw Configuration
# Auto-generated by test_qr_wizard.py

[signing]
mode = "nip46"

# Ephemeral client keys (UUID of Dumclaw)
client_sk = "{client_sk.to_hex()}"
client_pk = "{client_pk.to_hex()}"

# Bunker connection
bunker_pubkey = "{bunker_pubkey}"
bunker_secret = "{secret}"

# Relays
relays = {json.dumps(relays)}

[agent]
name = "Dumclaw"

[llm]
model = "granite4:1b"
"""

    config_file = config_dir / "config.toml"
    with open(config_file, "w") as f:
        f.write(config_content)

    keys_file = config_dir / "client_keys.json"
    keys_data = {
        "client_sk": client_sk.to_hex(),
        "client_pk": client_pk.to_hex(),
        "bunker_pubkey": bunker_pubkey,
        "relays": relays,
    }
    with open(keys_file, "w") as f:
        json.dump(keys_data, f, indent=2)

    print(f"  Config saved to: {config_file}")
    print(f"  Keys saved to: {keys_file}")
    print("\n[COMPLETE] Setup successful!")
    print("  Run: dumclaw web")


async def main():
    print_banner()

    flow_choice = select_flow()
    keys, client_sk, client_pk = generate_ephemeral_keys()

    if flow_choice == "1":
        uri, secret = create_uri_qr_flow(client_pk, RELAYS)

        try:
            import qrcode

            qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_L)
            qr.add_data(uri)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            img.save("dumclaw_qr.png")
            print("\n  QR code saved to: dumclaw_qr.png")
        except Exception as e:
            print(f"\n  (QR generation skipped: {e})")

        print(f"\n  URI: {uri}")
        print("\n  Waiting for connection...")

        bunker_pubkey = await wait_for_bunker_qr(
            client_sk, client_pk, RELAYS, secret, TIMEOUT_SECONDS
        )

    else:
        print("\n  Paste your bunker URI (bunker://... or nostrconnect://...):")
        uri = input("  URI: ").strip()

        bunker_pubkey, relays, secret = parse_paste_uri(uri)

        bunker_pubkey = await send_connect_request_paste(
            keys, client_sk, client_pk, bunker_pubkey, relays, secret
        )

    if bunker_pubkey:
        save_config(client_sk, client_pk, bunker_pubkey, RELAYS, secret)
    else:
        print("\n[FAILED] Could not establish connection")
        print("  Try again or check bunker status")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
