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
    relays: list = field(default_factory=list)
    status: str = "pending"  # pending, waiting, connected, error
    error: str | None = None

    def __post_init__(self):
        if self.relays is None:
            self.relays = [
                "wss://relay.primal.net",
                "wss://relay.snort.social",
                "wss://nos.lol",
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

    def __init__(self, state_dir: Path | None = None):
        self.state_dir = state_dir or Path.home() / ".dumclaw"
        self.state_file = self.state_dir / "setup_state.json"
        self.keys: Keys | None = None
        self.state: SetupState | None = None
        self._listeners: list = []
        self._connection_task: asyncio.Task | None = None

    def generate_qr_data(self, relays: list | None = None) -> dict:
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
            relays = (
                self.state.relays
                if self.state
                else [
                    "wss://relay.primal.net",
                    "wss://relay.snort.social",
                    "wss://nos.lol",
                ]
            )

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
            "client_secret": self.keys.secret_key().to_hex(),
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
            return data["uri"]
        return f"nostrconnect://{self.state.client_pubkey}?secret={self.state.secret}&name=Dumclaw"

    def _save_state(self):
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
        self, timeout: int = 120, progress_callback: Callable | None = None
    ) -> str:
        """
        Wait for bunker to connect (simplified NIP-46 flow).

        Flow:
        1. Subscribe for kind 24133 events
        2. Send connect request
        3. Wait for "ack" response
        4. Return bunker pubkey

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
        sk = self.keys.secret_key()

        async def try_relay(relay: str) -> str | None:
            """Try single relay, return bunker_pubkey on success."""
            import websockets

            print(f"[QR Setup] Connecting to {relay}...", flush=True)
            try:
                ws = await websockets.connect(relay, ping_interval=None)
            except Exception as e:
                print(f"[QR Setup] Failed to connect to {relay}: {e}", flush=True)
                return None

            try:
                # Subscribe for responses
                since_time = int(time.time())
                sub_id = f"setup_{int(time.time())}"
                await ws.send(
                    json.dumps(
                        ["REQ", sub_id, {"kinds": [24133], "#p": [client_pk], "since": since_time}]
                    )
                )
                print(f"[QR Setup] Subscribed on {relay}", flush=True)

                # Send connect request
                request = {
                    "id": f"con_{int(time.time() * 1000)}",
                    "method": "connect",
                    "params": [
                        self.state.secret,
                        "Dumclaw Setup",
                        "get_public_key,sign_event,nip44_encrypt,nip44_decrypt",
                    ],
                }

                encrypted = nip44_encrypt(
                    sk, PublicKey.parse(client_pk), json.dumps(request), Nip44Version.V2
                )

                builder = EventBuilder(Kind(24133), encrypted)
                signed = builder.build(self.keys.public_key()).sign_with_keys(self.keys)
                event = json.loads(signed.as_json())

                await ws.send(json.dumps(["EVENT", event]))
                print(f"[QR Setup] Sent connect request on {relay}", flush=True)

                # Wait for bunker response
                start = time.time()
                while time.time() - start < timeout:
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=5)
                        data = json.loads(msg)
                        print(f"[QR Setup] {data[0]} on {relay}", flush=True)

                        if data[0] == "EVENT" and len(data) > 2:
                            bunker_pk = data[2]["pubkey"]
                            try:
                                decrypted = nip44_decrypt(
                                    sk, PublicKey.parse(bunker_pk), data[2]["content"]
                                )
                                response = json.loads(decrypted)
                                print(f"[QR Setup] Response: {response}", flush=True)

                                result = response.get("result", "")
                                # Check for "ack" or encrypted key format (base64..., )
                                if result == "ack" or (
                                    isinstance(result, str) and result.endswith(", ")
                                ):
                                    # Extract new secret if bunker provided one
                                    if isinstance(result, str) and result.endswith(", "):
                                        self.state.secret = result[:-2]
                                    print("[QR Setup] ✓ Connected!", flush=True)
                                    self.state.bunker_pubkey = bunker_pk
                                    self.state.status = "connected"
                                    self._save_state()
                                    await ws.close()
                                    return bunker_pk
                                elif response.get("error"):
                                    print(f"[QR Setup] Error: {response['error']}", flush=True)
                                    break
                            except Exception as e:
                                print(f"[QR Setup] Decrypt failed: {e}", flush=True)

                    except asyncio.CancelledError:
                        print(f"[QR Setup] Cancelled on {relay}", flush=True)
                        break
                    except TimeoutError:
                        # No message, keep waiting
                        continue
                    except Exception as e:
                        # Any other recv error - connection might be closed, keep trying
                        print(f"[QR Setup] Recv error on {relay}: {type(e).__name__}", flush=True)
                        continue

                print(
                    f"[QR Setup] No bunker response on {relay} after {int(time.time() - start)}s",
                    flush=True,
                )

            except asyncio.CancelledError:
                print(f"[QR Setup] Cancelled on {relay}", flush=True)
            except Exception as e:
                print(f"[QR Setup] Relay error {relay}: {type(e).__name__}: {e}", flush=True)
                if progress_callback:
                    progress_callback("error", f"Relay {relay} failed: {e}")

            finally:
                try:
                    await ws.close()
                except Exception:
                    pass

            return None

        # Run all relays
        if progress_callback:
            progress_callback("waiting", "Waiting for bunker connection...")

        print(f"[QR Setup] Waiting up to {timeout}s for bunker...", flush=True)

        tasks = [asyncio.create_task(try_relay(r)) for r in self.state.relays]

        try:
            done, pending = await asyncio.wait(
                tasks, timeout=timeout, return_when=asyncio.FIRST_COMPLETED
            )
        except asyncio.CancelledError:
            print("[QR Setup] Wait was cancelled", flush=True)
            for task in tasks:
                if not task.done():
                    task.cancel()
            raise TimeoutError("Connection cancelled") from None

        for task in pending:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception as e:
                print(f"[QR Setup] Pending task error: {e}", flush=True)

        for task in done:
            try:
                result = task.result()
                if result and isinstance(result, str):
                    if progress_callback:
                        progress_callback("connected", "Connected to bunker!")
                    return result
            except asyncio.CancelledError:
                pass
            except Exception as e:
                print(f"[QR Setup] Task error: {e}", flush=True)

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
                    # Subscribe for responses
                    since_time = int(time.time())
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
                    builder = EventBuilder(Kind(24133), encrypted)
                    builder = builder.tags([Tag.parse(["p", bunker_pk])])
                    signed = builder.build(self.keys.public_key()).sign_with_keys(self.keys)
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
                                # Decrypt response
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

    def clear(self):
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
