"""
Dumclaw Setup Flow Module

Handles the QR code setup flow for connecting to a NIP-46 bunker.
"""

import asyncio
import json
import secrets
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

        secret = secrets.token_hex(16)

        relay_params = "&".join([f"relay={r}" for r in relays])
        uri = f"nostrconnect://{client_pk}?{relay_params}&secret={secret}&name=Dumclaw"

        self.state = SetupState(
            secret=secret, client_pubkey=client_pk, relays=relays, status="waiting"
        )

        # Save client keys to file BEFORE any network operations
        # This ensures we can decrypt messages from bunker later
        self.state_dir.mkdir(parents=True, exist_ok=True)
        client_keys_file = self.state_dir / "client_keys.json"
        client_keys = {
            "client_pubkey": self.keys.public_key().to_hex(),
            "client_nsec": self.keys.secret_key().to_hex(),
        }
        with open(client_keys_file, "w") as f:
            json.dump(client_keys, f)

        # Verify keys were saved
        if not client_keys_file.exists():
            raise RuntimeError("Failed to save client keys")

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

                    # QR FLOW: Wait for bunker to connect TO us
                    # Per Bunker.md - bunker initiates in QR flow
                    # We just subscribe and wait for incoming connect request

                    # Wait for incoming connect request from bunker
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

                                # Bunker encrypts TO us using bunker_privkey + client_pubkey
                                # We decrypt using client_sk + bunker_pubkey (sender)
                                try:
                                    decrypted = nip44_decrypt(
                                        sk, PublicKey.parse(bunker_pk), data[2]["content"]
                                    )
                                    response = json.loads(decrypted)
                                    print(f"[QR Setup] Decrypted: {response}", flush=True)

                                    # QR FLOW: Bunker sends a "connect" METHOD (not result)
                                    # Response format: {"id": "...", "method": "connect", "params": [...]}
                                    method = response.get("method", "")
                                    params = response.get("params", [])

                                    if method == "connect":
                                        # Validate secret from params
                                        provided_secret = params[1] if len(params) > 1 else ""
                                        if provided_secret != self.state.secret:
                                            print(
                                                f"[QR Setup] Secret mismatch: got {provided_secret}, expected {self.state.secret}",
                                                flush=True,
                                            )
                                            continue

                                        print(
                                            "[QR Setup] Received valid connect request from bunker!",
                                            flush=True,
                                        )

                                        # Send ACK response back to bunker
                                        ack_response = {
                                            "id": response.get("id", ""),
                                            "result": "ack",
                                        }
                                        encrypted_ack = nip44_encrypt(
                                            sk,
                                            PublicKey.parse(bunker_pk),
                                            json.dumps(ack_response),
                                            Nip44Version.V2,
                                        )

                                        ack_builder = EventBuilder(Kind(24133), encrypted_ack)
                                        ack_builder_with_tags = cast(Any, ack_builder).tags(
                                            [Tag.parse(["p", bunker_pk])]
                                        )
                                        ack_built = cast(Any, ack_builder_with_tags).build(
                                            self.keys.public_key()
                                        )
                                        ack_signed = cast(Any, ack_built).sign_with_keys(self.keys)
                                        ack_json = json.loads(ack_signed.as_json())
                                        await ws.send(json.dumps(["EVENT", ack_json]))
                                        print("[QR Setup] Sent ACK to bunker", flush=True)

                                        # Connection established - save bunker pubkey and return
                                        if self.state:
                                            self.state.bunker_pubkey = bunker_pk
                                            self.state.status = "connected"
                                        self._save_state()
                                        print("[QR Setup] Connected!", flush=True)
                                        return bunker_pk

                                    elif response.get("result") == "ack":
                                        # Fallback: also handle if bunker sends result=ack (paste flow style)
                                        print("[QR Setup] Got ack result", flush=True)
                                        if self.state:
                                            self.state.bunker_pubkey = bunker_pk
                                            self.state.status = "connected"
                                        self._save_state()
                                        print("[QR Setup] Connected!", flush=True)
                                        return bunker_pk

                                    elif response.get("result"):
                                        # Handle any truthy result (pubkey, echoed secret, etc.)
                                        print(
                                            f"[QR Setup] Got result: {response.get('result')}",
                                            flush=True,
                                        )
                                        if self.state:
                                            self.state.bunker_pubkey = bunker_pk
                                            self.state.status = "connected"
                                        self._save_state()
                                        print("[QR Setup] Connected!", flush=True)
                                        return bunker_pk

                                except Exception as e:
                                    print(f"[QR Setup] Decrypt failed: {e}")

                        except TimeoutError:
                            continue

                    print(f"[QR Setup] No bunker response on {relay}")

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
                                # Decrypt response - bunker encrypts TO us using bunker_privkey + client_pubkey
                                # We decrypt using client_sk + bunker_pubkey (sender)
                                try:
                                    decrypted = nip44_decrypt(
                                        sk, PublicKey.parse(bunker_pk), data[2]["content"]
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
