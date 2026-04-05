"""
Dumclaw Setup Flow Module

Handles the QR code setup flow for connecting to a NIP-46 bunker.
"""

import asyncio
import base64
import json
import os
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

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

    NOSTR_SDK_AVAILABLE = True
except ImportError:
    NOSTR_SDK_AVAILABLE = False


@dataclass
class SetupState:
    """State for the setup flow."""

    secret: str = ""
    client_pubkey: str = ""
    bunker_pubkey: str | None = None
    relays: list[str] = field(default_factory=list)
    status: str = "pending"  # pending, waiting, connected, error
    error: str | None = None

    def __post_init__(self) -> None:
        if self.relays is None:
            # Dedicated NIP-46 relays (from nostrconnect.org - better for ephemeral events)
            self.relays = [
                "wss://relay.nip46.com",
                "wss://relay.primal.net",
                "wss://relay.snort.social",
            ]


class SetupFlow:
    """
    Handles the QR code setup flow for connecting to a NIP-46 bunker.

    Flow:
    1. Generate QR code with secret S1
    2. User scans with Bunker app
    3. Bunker connects to Dumclaw
    4. Bunker sends its pubkey
    5. Dumclaw calls setup_key_in_bunker()
    """

    def __init__(self, state_dir: Path | None = None) -> None:
        self.state_dir = state_dir or Path.home() / ".dumclaw"
        self.state_file = self.state_dir / "setup_state.json"
        self.keys: Keys | None = None
        self.state: SetupState | None = None
        self._listeners: list[Callable[..., Any]] = []
        self._connection_task: asyncio.Task[None] | None = None

    @staticmethod
    def parse_bunker_uri(uri: str) -> dict[str, Any] | None:
        """
        Parse a bunker:// URI and extract components.

        Args:
            uri: The bunker URI string

        Returns dict with:
            - bunker_pubkey: Hex pubkey of bunker
            - secret: Connection secret
            - relays: List of relay URLs
            - name: App name (if provided)
        """
        if uri.startswith("bunker://"):
            uri = uri[9:]  # Remove bunker:// prefix
        elif uri.startswith("nostrconnect://"):
            uri = uri[14:]  # Remove nostrconnect:// prefix

        parts = uri.split("?")
        bunker_pubkey = parts[0]

        relays = []
        secret = ""
        name = ""

        if len(parts) > 1:
            params = parts[1].split("&")
            for param in params:
                if "=" in param:
                    key, value = param.split("=", 1)
                    if key == "relay":
                        relays.append(value)
                    elif key == "secret":
                        secret = value
                    elif key == "name":
                        name = value

        return {
            "bunker_pubkey": bunker_pubkey,
            "secret": secret,
            "relays": relays,
            "name": name,
        }

    def setup_from_uri(self, uri: str) -> dict[str, Any]:
        """
        Setup connection from a pasted bunker URI.

        Uses relays from the URI (user's best relays).

        Args:
            uri: The bunker:// or nostrconnect:// URI

        Returns dict with bunker info
        """
        parsed = self.parse_bunker_uri(uri)
        if not parsed:
            raise ValueError("Invalid bunker URI")

        if not NOSTR_SDK_AVAILABLE:
            raise RuntimeError("nostr-sdk not installed")

        # Generate fresh keys for this connection
        self.keys = Keys.generate()
        client_pk = self.keys.public_key().to_hex()
        client_sk_hex = self.keys.secret_key().to_hex()

        # Use relays from URI
        relays = parsed["relays"]

        self.state = SetupState(
            secret=parsed["secret"],
            client_pubkey=client_pk,
            bunker_pubkey=parsed["bunker_pubkey"],
            relays=relays,
            status="waiting",
        )

        # Save keys for later use
        self.state_dir.mkdir(parents=True, exist_ok=True)
        keys_file = self.state_dir / "client_keys.json"
        with open(keys_file, "w") as f:
            json.dump(
                {
                    "client_npub": client_pk,
                    "client_nsec": client_sk_hex,
                    "bunker_pubkey": parsed["bunker_pubkey"],
                    "relays": relays,
                },
                f,
            )

        return parsed

    def generate_qr_data(self, relays: list[str] | None = None) -> dict[str, Any]:
        """
        Generate data for QR code display.

        Args:
            relays: List of relay URLs (uses defaults if None)

        Returns dict with:
        - uri: The nostrconnect:// URI
        - secret: The secret for the connection
        - client_pubkey: Dumclaw's public key
        """
        if not NOSTR_SDK_AVAILABLE:
            raise RuntimeError("nostr-sdk not installed")

        if relays is None:
            # QR flow: ALWAYS use our best NIP-46 relays
            relays = [
                "wss://relay.nip46.com",
                "wss://relay.primal.net",
                "wss://relay.snort.social",
            ]

        self.keys = Keys.generate()
        client_pk = self.keys.public_key().to_hex()

        secret_bytes = os.urandom(32)
        secret = base64.b64encode(secret_bytes).decode()

        relay_params = "&".join([f"relay={r}" for r in relays])
        uri = f"nostrconnect://{client_pk}?{relay_params}&secret={secret}&name=Dumclaw"

        self.state = SetupState(
            secret=secret, client_pubkey=client_pk, relays=relays, status="waiting"
        )

        # Save client keys to file for later use
        self.state_dir.mkdir(parents=True, exist_ok=True)
        client_keys_file = self.state_dir / "client_keys.json"
        client_keys = {
            "client_pubkey": self.keys.public_key().to_hex(),
            "client_nsec": self.keys.secret_key().to_hex(),
        }
        with open(client_keys_file, "w") as f:
            json.dump(client_keys, f)

        self._save_state()

        return {
            "uri": uri,
            "secret": secret,
            "client_pubkey": client_pk,
            "relays": relays,
        }

    def get_qr_uri(self) -> str:
        """Get the connection URI for QR code."""
        if not self.state:
            data = self.generate_qr_data()
            return cast(str, data["uri"])
        return f"nostrconnect://{self.state.client_pubkey}?secret={self.state.secret}&name=Dumclaw"

    def _save_state(self) -> None:
        """Save setup state to disk."""
        if not self.state:
            return

        self.state_dir.mkdir(parents=True, exist_ok=True)
        with open(self.state_file, "w") as f:
            json.dump(
                {
                    "secret": self.state.secret,
                    "client_pubkey": self.state.client_pubkey,
                    "bunker_pubkey": self.state.bunker_pubkey,
                    "relays": self.state.relays,
                    "status": self.state.status,
                },
                f,
            )

    def _load_state(self) -> bool:
        """Load existing setup state."""
        if not self.state_file.exists():
            return False

        try:
            with open(self.state_file) as f:
                data = json.load(f)

            self.state = SetupState(
                secret=data.get("secret", ""),
                client_pubkey=data.get("client_pubkey", ""),
                bunker_pubkey=data.get("bunker_pubkey"),
                relays=data.get("relays", self.state.relays if self.state else SetupState().relays),
                status=data.get("status", "pending"),
            )

            # Restore keys if we have the secret key stored
            if self.state.secret:
                # We can't restore keys from just the secret - need the client_sk
                # So we'll regenerate and expect re-setup
                pass

            return True
        except Exception:
            return False

    async def wait_for_connection(
        self, timeout: int = 120, progress_callback: Callable[..., Any] | None = None
    ) -> str:
        """
        Wait for bunker to connect.

        Args:
            timeout: Seconds to wait for connection
            progress_callback: Optional callback(scanner_status, message)

        Returns:
            Bunker pubkey if successful
        """
        if not NOSTR_SDK_AVAILABLE:
            raise RuntimeError("nostr-sdk not installed")

        if not self.keys or not self.state:
            raise RuntimeError("Call generate_qr_data() first")

        client_pk = self.state.client_pubkey

        async def try_relay(relay: str) -> str | None:
            try:
                import websockets

                assert self.keys is not None
                sk = self.keys.secret_key()

                async with websockets.connect(relay, ping_interval=None) as ws:
                    # Subscribe for responses - include events from 10s ago (ephemeral events may not persist)
                    since_time = int(time.time()) - 10
                    sub_id = f"setup_{int(time.time())}"
                    await ws.send(
                        json.dumps(
                            [
                                "REQ",
                                sub_id,
                                {"kinds": [24133], "#p": [client_pk], "since": since_time},
                            ]
                        )
                    )

                    # Wait for EOSE to confirm subscription
                    eose_received = False
                    start = time.time()
                    while time.time() - start < 5:
                        try:
                            msg = await asyncio.wait_for(ws.recv(), timeout=2)
                            data = json.loads(msg)
                            if data[0] == "EOSE" and data[1] == sub_id:
                                eose_received = True
                                break
                        except TimeoutError:
                            break

                    print(f"[QR Setup] Subscribed on {relay}, EOSE: {eose_received}", flush=True)

                    # Send connect request
                    req_id = f"con_{int(time.time() * 1000)}"
                    request = {
                        "id": req_id,
                        "method": "connect",
                        "params": [
                            client_pk,
                            self.state.secret if self.state else "",
                            "get_public_key,sign_event,nip44_encrypt,nip44_decrypt",
                        ],
                    }

                    encrypted = nip44_encrypt(
                        sk, PublicKey.parse(client_pk), json.dumps(request), Nip44Version.V2
                    )

                    # Build event - no p-tag since we don't know bunker's pubkey yet
                    builder = EventBuilder(Kind(24133), encrypted)
                    built = cast(Any, builder).build(self.keys.public_key())
                    signed = cast(Any, built).sign_with_keys(self.keys)
                    event = json.loads(signed.as_json())

                    await ws.send(json.dumps(["EVENT", event]))
                    print(f"[QR Setup] Sent connect request on {relay}", flush=True)

                    # Wait for response
                    start = time.time()
                    events_received = 0
                    while time.time() - start < timeout:
                        try:
                            msg = await asyncio.wait_for(ws.recv(), timeout=5)
                            data = json.loads(msg)
                            events_received += 1
                            print(f"[QR Setup] Received {data[0]} on {relay}", flush=True)

                            if data[0] == "EVENT" and len(data) > 2:
                                bunker_pk = data[2]["pubkey"]

                                # Try to decrypt - bunker encrypts TO us using our client pubkey
                                try:
                                    decrypted = nip44_decrypt(
                                        sk, self.keys.public_key(), data[2]["content"]
                                    )
                                    response = json.loads(decrypted)
                                    print(f"[QR Setup] Decrypted response: {response}", flush=True)

                                    result = response.get("result", "")

                                    # Check for ack or encrypted key format (base64..., )
                                    if result == "ack" or (
                                        isinstance(result, str) and result.endswith(", ")
                                    ):
                                        # Got initial ack - now require Amber signature for confirmation
                                        print(
                                            "[QR Setup] Connection ack received, waiting for Amber signature...",
                                            flush=True,
                                        )
                                        print(
                                            "[QR Setup] Check Amber to confirm Dumclaw connection!",
                                            flush=True,
                                        )

                                        # Extract secret if provided
                                        if isinstance(result, str) and result.endswith(", "):
                                            if self.state:
                                                self.state.secret = result[:-2]
                                            print("[QR Setup] Got bunker secret")

                                        # Now request Amber signature for connection confirmation
                                        await asyncio.sleep(0.3)

                                        # Subscribe for signed event response
                                        confirm_sub_id = f"confirm_{int(time.time())}"
                                        await ws.send(
                                            json.dumps(
                                                [
                                                    "REQ",
                                                    confirm_sub_id,
                                                    {
                                                        "kinds": [24133],
                                                        "#p": [client_pk],
                                                        "since": int(time.time()) - 5,
                                                    },
                                                ]
                                            )
                                        )
                                        await asyncio.sleep(0.2)

                                        # Send sign_event request for kind 0 (connection confirmation)
                                        event_data = json.dumps(
                                            {
                                                "kind": 0,
                                                "content": json.dumps(
                                                    {"app": "Dumclaw", "action": "connect"}
                                                ),
                                                "tags": [["connect", bunker_pk]],
                                                "created_at": int(time.time()),
                                            }
                                        )
                                        sign_req_id = f"sign_{int(time.time() * 1000)}"
                                        sign_request = {
                                            "id": sign_req_id,
                                            "method": "sign_event",
                                            "params": [event_data],
                                        }
                                        encrypted_sign = nip44_encrypt(
                                            sk,
                                            PublicKey.parse(bunker_pk),
                                            json.dumps(sign_request),
                                            Nip44Version.V2,
                                        )
                                        sign_builder = EventBuilder(Kind(24133), encrypted_sign)
                                        sign_builder_with_tags = cast(Any, sign_builder).tags(
                                            [Tag.parse(["p", bunker_pk])]
                                        )
                                        sign_built = cast(Any, sign_builder_with_tags).build(
                                            self.keys.public_key()
                                        )
                                        sign_event = cast(Any, sign_built).sign_with_keys(self.keys)
                                        sign_event_json = json.loads(sign_event.as_json())
                                        await ws.send(json.dumps(["EVENT", sign_event_json]))
                                        print(
                                            "[QR Setup] Waiting for Amber signature...", flush=True
                                        )

                                        # Wait for signed event from Amber
                                        confirm_start = time.time()
                                        while time.time() - confirm_start < 60:
                                            try:
                                                confirm_msg = await asyncio.wait_for(
                                                    ws.recv(), timeout=5
                                                )
                                                confirm_data = json.loads(confirm_msg)

                                                if (
                                                    confirm_data[0] == "EVENT"
                                                    and len(confirm_data) > 2
                                                ):
                                                    if confirm_data[2]["pubkey"] == bunker_pk:
                                                        try:
                                                            # Bunker encrypts TO us using our client pubkey
                                                            confirm_decrypted = nip44_decrypt(
                                                                sk,
                                                                self.keys.public_key(),
                                                                confirm_data[2]["content"],
                                                            )
                                                            confirm_response = json.loads(
                                                                confirm_decrypted
                                                            )

                                                            if confirm_response.get("result"):
                                                                # Got signed event!
                                                                print(
                                                                    "[QR Setup] ✓ Amber signature received!",
                                                                    flush=True,
                                                                )

                                                                await ws.close()
                                                                if self.state:
                                                                    self.state.bunker_pubkey = (
                                                                        bunker_pk
                                                                    )
                                                                    self.state.status = "connected"
                                                                self._save_state()
                                                                print(
                                                                    "[QR Setup] Connection confirmed!"
                                                                )
                                                                return cast(str, bunker_pk)
                                                            elif confirm_response.get("error"):
                                                                print(
                                                                    f"[QR Setup] Amber denied: {confirm_response.get('error')}",
                                                                    flush=True,
                                                                )
                                                        except Exception:
                                                            pass
                                            except TimeoutError:
                                                if int(time.time() - confirm_start) % 10 == 0:
                                                    print(
                                                        f"[QR Setup] Waiting for Amber... ({int(time.time() - confirm_start)}s)",
                                                        flush=True,
                                                    )

                                        print(
                                            "[QR Setup] Timeout waiting for Amber signature",
                                            flush=True,
                                        )
                                        return None
                                    elif response.get("error"):
                                        if progress_callback:
                                            progress_callback(
                                                "error",
                                                f"Relay {relay} error: {response.get('error')}",
                                            )
                                        return None
                                except Exception as e:
                                    print(f"[QR Setup] Decrypt failed: {e}")

                        except TimeoutError:
                            continue

                    print(
                        f"[QR Setup] No bunker response on {relay} after {events_received} events"
                    )

            except Exception as e:
                print(f"[QR Setup] Relay {relay} error: {e}")
                if progress_callback:
                    progress_callback("error", f"Relay {relay} failed: {e}")

            return None

        # Try all relays in parallel
        if progress_callback:
            progress_callback("waiting", "Waiting for bunker connection...")

        # Create tasks
        tasks = [asyncio.create_task(try_relay(r)) for r in self.state.relays]

        # IMPORTANT: Use ALL_COMPLETED not FIRST_COMPLETED!
        # If FIRST_COMPLETED and nip17 fails fast with NIP-42 AUTH,
        # asyncio.wait() returns immediately - code gives up before you can scan.
        # This caused "instant skip" bug where QR scan was never attempted.
        done, pending = await asyncio.wait(
            tasks, timeout=timeout, return_when=asyncio.ALL_COMPLETED
        )

        # Cancel pending tasks
        for task in pending:
            task.cancel()

        # Check results
        for task in done:
            result = task.result()
            if result and isinstance(result, str):
                if progress_callback:
                    progress_callback("connected", "Connected to bunker!")
                return result

        raise TimeoutError("Connection timeout - did you scan with Bunker?")

    def is_connected(self) -> bool:
        """Check if we have an active connection."""
        return self.state is not None and self.state.status == "connected"

    def get_bunker_pubkey(self) -> str | None:
        """Get the connected bunker pubkey."""
        if self.state:
            return self.state.bunker_pubkey
        return None

    def get_client_keys(self) -> Keys | None:
        """Get the client keys (for signing requests to bunker)."""
        return self.keys

    async def get_dumclaw_pubkey(self, timeout: float = 15) -> str | None:
        """
        Get Dumclaw's actual pubkey from bunker after connection.

        Call this after wait_for_connection() succeeds to get the real
        user pubkey that the bunker manages.

        Args:
            timeout: Seconds to wait for response

        Returns:
            Dumclaw's actual hex pubkey, or None on failure
        """
        if not self.keys or not self.state or not self.state.bunker_pubkey:
            print("[QR Setup] Cannot get pubkey: no active connection")
            return None

        import websockets

        sk = self.keys.secret_key()
        client_pk = self.keys.public_key().to_hex()
        bunker_pk = self.state.bunker_pubkey

        async def try_relay(relay: str) -> str | None:
            try:
                relay_url = relay.rstrip("/")
                async with websockets.connect(relay_url, ping_interval=None) as ws:
                    # Subscribe for responses - include events from 10s ago (ephemeral events may not persist)
                    since_time = int(time.time()) - 10
                    sub_id = f"pubkey_{int(time.time())}"
                    await ws.send(
                        json.dumps(
                            [
                                "REQ",
                                sub_id,
                                {"kinds": [24133], "#p": [client_pk], "since": since_time},
                            ]
                        )
                    )

                    # Wait for EOSE
                    eose_received = False
                    start = time.time()
                    while time.time() - start < 5:
                        try:
                            msg = await asyncio.wait_for(ws.recv(), timeout=2)
                            data = json.loads(msg)
                            if data[0] == "EOSE" and data[1] == sub_id:
                                eose_received = True
                                break
                        except TimeoutError:
                            break

                    print(
                        f"[QR Setup] Subscribed for pubkey on {relay}, EOSE: {eose_received}",
                        flush=True,
                    )

                    # Send get_public_key request (params: empty)
                    req_id = f"gpk_{int(time.time() * 1000)}"
                    request = {"id": req_id, "method": "get_public_key", "params": []}

                    encrypted = nip44_encrypt(
                        sk, PublicKey.parse(bunker_pk), json.dumps(request), Nip44Version.V2
                    )

                    # Build event WITH p-tag per NIP-46 spec
                    assert self.keys is not None
                    builder = EventBuilder(Kind(24133), encrypted)
                    builder_with_tags = cast(Any, builder).tags([Tag.parse(["p", bunker_pk])])
                    built = cast(Any, builder_with_tags).build(self.keys.public_key())
                    signed = cast(Any, built).sign_with_keys(self.keys)
                    event = json.loads(signed.as_json())

                    await ws.send(json.dumps(["EVENT", event]))
                    print(f"[QR Setup] Sent get_public_key request on {relay}", flush=True)

                    # Wait for response
                    start = time.time()
                    while time.time() - start < timeout:
                        try:
                            msg = await asyncio.wait_for(ws.recv(), timeout=5)
                            data = json.loads(msg)

                            if data[0] == "EVENT" and len(data) > 2:
                                # Decrypt response - bunker encrypts TO us using our client pubkey
                                try:
                                    decrypted = nip44_decrypt(
                                        sk, self.keys.public_key(), data[2]["content"]
                                    )
                                    response = json.loads(decrypted)
                                    print(
                                        f"[QR Setup] Decrypted pubkey response: {response}",
                                        flush=True,
                                    )

                                    # Check if this is our response by ID
                                    if response.get("id") == req_id and response.get("result"):
                                        result = response["result"]
                                        # Validate it's a valid hex pubkey
                                        if isinstance(result, str) and len(result) == 64:
                                            print(
                                                f"[QR Setup] Got Dumclaw pubkey: {result[:20]}..."
                                            )
                                            return result
                                except Exception as e:
                                    print(f"[QR Setup] Decrypt failed: {e}")

                        except TimeoutError:
                            continue

                    print(f"[QR Setup] Timeout waiting for pubkey on {relay}")
                    return None

            except Exception as e:
                print(f"[QR Setup] Relay {relay} error getting pubkey: {e}")
                return None

        # Try all relays in parallel
        tasks = [asyncio.create_task(try_relay(r)) for r in self.state.relays]
        done, _pending = await asyncio.wait(tasks, timeout=timeout)

        for task in done:
            result = task.result()
            if result:
                return result

        print("[QR Setup] No pubkey response from any relay")
        return None

    def clear(self) -> None:
        """Clear setup state and start fresh."""
        if self.state_file.exists():
            self.state_file.unlink()
        self.state = None
        self.keys = None


def generate_ascii_qr(uri: str) -> str:
    """Generate ASCII QR code for terminal display."""
    try:
        import qrcode
    except ImportError:
        return "Install qrcode: pip install qrcode[pil]"

    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=4,
        border=2,
    )
    qr.add_data(uri)
    qr.make(fit=True)

    lines = ["\n" + "=" * 50]
    lines.append("  SCAN THIS QR CODE WITH YOUR NIP-46 BUNKER")
    lines.append("=" * 50 + "\n")

    for row in qr.modules:
        line = ""
        for cell in row:
            line += "██" if cell else "  "
        lines.append(line)

    lines.append("\n" + "-" * 50)
    lines.append("  OR COPY THIS URI:")
    lines.append("-" * 50)
    lines.append(uri)
    lines.append("-" * 50 + "\n")

    return "\n".join(lines)
