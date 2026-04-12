"""
NIP-46 Remote Signer Client for Dumclaw.

Implements NIP-46 protocol for connecting to remote signers (bunkers)
and requesting event signing (like sending DMs).

Based on NIP-46 spec and confirmed working implementation from docs/Bunker.md
"""

import asyncio
import json
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from nostr_sdk import (
    Event,
    EventBuilder,
    Keys,
    Kind,
    Nip44Version,
    PublicKey,
    Tag,
    nip44_decrypt,
    nip44_encrypt,
)

NIP46_KIND = 24133
NIP46_RELAYS = ["wss://relay.nip46.com", "wss://relay.primal.net", "wss://relay.damus.io"]
CLIENT_KEYS_FILE = Path.home() / ".dumclaw" / "client_keys.json"


def parse_bunker_uri(uri: str) -> dict[str, Any] | None:
    """
    Parse a bunker URI into components.

    Supports formats:
    - bunker://<pubkey>?relay=<url>&relay=<url>
    - nostrconnect://<pubkey>?relay=<url>&secret=<secret>&name=<name>

    Returns:
        dict with keys: pubkey, relays, secret (optional), name (optional)
        None if parsing fails
    """
    try:
        if uri.startswith("bunker://"):
            uri = uri[9:]  # Remove bunker://
        elif uri.startswith("nostrconnect://"):
            uri = uri[14:]  # Remove nostrconnect://
        else:
            return None

        if "?" not in uri:
            return {"pubkey": uri, "relays": [], "secret": None, "name": None}

        pubkey_part, query_part = uri.split("?", 1)
        pubkey = pubkey_part.strip("/")

        params: dict[str, Any] = {"relays": []}
        for pair in query_part.split("&"):
            if "=" in pair:
                key, value = pair.split("=", 1)
                key = key.strip()
                value = value.strip()

                if key == "relay":
                    relays_list = params.get("relays", [])
                    if not isinstance(relays_list, list):
                        relays_list = []
                    relays_list.append(value)
                    params["relays"] = relays_list
                elif key in ("secret", "name"):
                    params[key] = value

        return {
            "pubkey": pubkey,
            "relays": params.get("relays", []),
            "secret": params.get("secret"),
            "name": params.get("name"),
        }
    except Exception:
        return None


@dataclass
class NIP46Response:
    id: str
    result: str | None
    error: str | None


class Nip46Client:
    """
    NIP-46 client for remote signing via bunker.

    Flow:
    1. connect() - sends connect request, waits for ack
    2. After ack, get_public_key() returns actual user pubkey
    3. Use user pubkey for signing DMs
    """

    def __init__(self, bunker_pubkey: str, local_keys: Keys, relays: list[str] | None = None):
        self.bunker_pubkey = PublicKey.parse(bunker_pubkey)
        self.local_keys = local_keys
        self.temp_pubkey = local_keys.public_key()
        self.relays = relays or NIP46_RELAYS
        self._connected = False
        self._user_pubkey: str | None = None
        self._encryption_key: str | None = None
        self._pending_requests: dict[str, asyncio.Future[Any]] = {}
        self._ws: Any = None
        self._relay_url: str | None = None

    async def connect(self, passphrase: str | None = None) -> bool:
        """
        Connect to bunker using NIP-46 protocol over WebSocket.
        """
        import websockets

        async def try_relay(relay: str) -> Any:
            """Try to connect via a single relay. Returns ws on success, None on failure."""
            try:
                relay_url = relay.rstrip("/")
                ws = await websockets.connect(relay_url, ping_interval=None, open_timeout=30)

                await ws.send(
                    json.dumps(
                        [
                            "REQ",
                            "t1",
                            {
                                "kinds": [NIP46_KIND],
                                "#p": [self.temp_pubkey.to_hex()],
                                "since": int(time.time()) - 60,
                            },
                        ]
                    )
                )
                await asyncio.sleep(0.2)

                params = [self.temp_pubkey.to_hex()]
                if passphrase:
                    params.append(passphrase)
                # Request permissions - triggers user dialog in Amber for approval
                params.append("get_public_key,sign_event,nip44_encrypt,nip44_decrypt")

                request = {"id": "c1", "method": "connect", "params": params}
                encrypted = nip44_encrypt(
                    self.local_keys.secret_key(),
                    self.bunker_pubkey,
                    json.dumps(request),
                    Nip44Version.V2,
                )
                ev = EventBuilder(Kind(NIP46_KIND), encrypted)
                cast(Any, ev).tags([Tag.parse(["p", self.bunker_pubkey.to_hex()])])
                ev = cast(Any, ev).build(self.temp_pubkey)
                ev = cast(Any, ev).sign_with_keys(self.local_keys)
                await ws.send(json.dumps(["EVENT", json.loads(ev.as_json())]))

                for _ in range(10):
                    msg = await asyncio.wait_for(ws.recv(), timeout=2)
                    data = json.loads(msg)

                    if data[0] == "EVENT" and len(data) > 2:
                        pubkey = data[2].get("pubkey", "")
                        if pubkey == self.bunker_pubkey.to_hex():
                            try:
                                decrypted = nip44_decrypt(
                                    self.local_keys.secret_key(),
                                    self.bunker_pubkey,
                                    data[2]["content"],
                                )
                                response = json.loads(decrypted)
                                result = response.get("result", "")
                                if result == "ack" or (
                                    isinstance(result, str) and result.endswith(", ")
                                ):
                                    if isinstance(result, str) and result.endswith(", "):
                                        self._encryption_key = result[:-2]
                                    self._ws = ws
                                    self._relay_url = relay_url
                                    self._connected = True
                                    return ws
                            except Exception:
                                pass

                await ws.close()
                return None
            except Exception as e:
                print(f"Relay {relay} failed: {e}")
                return None

        for relay in self.relays:
            ws = await try_relay(relay)
            if ws:
                return True

        print("No bunker response from any relay")
        return False

    async def get_public_key(self) -> str | None:
        """
        Get the user's actual public key from bunker.

        IMPORTANT: After connect returns ack, call this with empty params.
        The response contains the real user pubkey, NOT the passphrase pubkey.

        Returns:
            User's public key hex, or None on error
        """
        # No params needed - connection already established after ack
        response = await self._send_request("get_public_key", [])

        if response.result and self._is_valid_hex(response.result):
            self._user_pubkey = response.result
            return self._user_pubkey

        if response.error:
            print(f"get_public_key error: {response.error}")

        return None

    def _is_valid_hex(self, s: str) -> bool:
        """Check if string is valid 64-char hex."""
        return bool(s and len(s) == 64 and all(c in "0123456789abcdef" for c in s.lower()))

    async def _send_request(self, method: str, params: list[Any]) -> NIP46Response:
        """Send a NIP-46 request and wait for response over WebSocket."""
        if not self._connected or not self._ws:
            return NIP46Response(id="", result=None, error="Not connected")

        request_id = str(uuid.uuid4())

        # Encrypt request using NIP-44
        request_data = {"id": request_id, "method": method, "params": params}
        encrypted = nip44_encrypt(
            self.local_keys.secret_key(),
            self.bunker_pubkey,
            json.dumps(request_data),
            Nip44Version.V2,
        )

        # Create and sign event WITH p-tag per NIP-46 spec
        builder = EventBuilder(Kind(NIP46_KIND), encrypted)
        cast(Any, builder).tags([Tag.parse(["p", self.bunker_pubkey.to_hex()])])
        event = cast(Any, builder).build(self.temp_pubkey)
        event = cast(Any, event).sign_with_keys(self.local_keys)
        event_json = json.loads(event.as_json())

        # Subscribe to response - use recent time window to catch bunker response
        since_time = int(time.time())
        sub_id = f"req_{since_time}"

        # Close any existing subscription to this ID first
        await self._ws.send(json.dumps(["CLOSE", sub_id]))
        await asyncio.sleep(0.1)

        # Fresh subscription with time window back a bit
        await self._ws.send(
            json.dumps(
                [
                    "REQ",
                    sub_id,
                    {
                        "kinds": [NIP46_KIND],
                        "#p": [self.temp_pubkey.to_hex()],
                        "since": since_time - 5,  # Go back 5s to catch response
                    },
                ]
            )
        )
        await asyncio.sleep(0.2)

        # Send event
        await self._ws.send(json.dumps(["EVENT", event_json]))

        # Wait for response
        start = time.time()
        while time.time() - start < 30:
            try:
                msg = await asyncio.wait_for(self._ws.recv(), timeout=5)
                data = json.loads(msg)

                if data[0] == "EVENT" and len(data) > 2:
                    try:
                        decrypted = nip44_decrypt(
                            self.local_keys.secret_key(),
                            PublicKey.parse(data[2]["pubkey"]),
                            data[2]["content"],
                        )
                        response = json.loads(decrypted)

                        if response.get("id") == request_id:
                            return NIP46Response(
                                id=response.get("id", ""),
                                result=response.get("result"),
                                error=response.get("error"),
                            )
                    except Exception:
                        pass
                elif data[0] == "EOSE":
                    pass
            except TimeoutError:
                continue

        return NIP46Response(id=request_id, result=None, error="Timeout")

    async def nip04_encrypt(self, pubkey: str, plaintext: str) -> str | None:
        """
        Encrypt content using NIP-04 via bunker.

        Note: NIP-46 uses NIP-04 for content encryption.
        """
        response = await self._send_request("nip04_encrypt", [pubkey, plaintext])
        return response.result

    async def nip04_decrypt(self, pubkey: str, ciphertext: str) -> str | None:
        """Decrypt content using NIP-04 via bunker."""
        response = await self._send_request("nip04_decrypt", [pubkey, ciphertext])
        return response.result

    async def sign_event(self, event_json: str) -> str | None:
        """Request event signing from bunker."""
        response = await self._send_request("sign_event", [event_json])
        if response.error:
            print(f"sign_event error: {response.error}")
            # Return None on error - caller should check and handle
            return None
        return response.result

    async def send_dm(self, recipient_npub: str, message: str) -> bool:
        """
        Send a DM using the bunker.

        Uses the actual user pubkey (from get_public_key) for the DM.
        """
        try:
            recipient_pk = PublicKey.parse(recipient_npub)
            recipient_hex = recipient_pk.to_hex()

            # Get user pubkey if not already set
            if not self._user_pubkey:
                await self.get_public_key()
            if not self._user_pubkey:
                print("Failed to get user pubkey")
                return False

            # Encrypt message with recipient using NIP-04
            encrypted_content = await self.nip04_encrypt(recipient_hex, message)
            if not encrypted_content:
                print("Failed to encrypt message")
                return False

            # Request bunker to sign the event (kind 4 DM)
            event_json = json.dumps(
                {
                    "pubkey": self._user_pubkey,
                    "kind": 4,
                    "content": encrypted_content,
                    "tags": [["p", recipient_hex]],
                    "created_at": int(time.time()),
                }
            )

            signed = await self.sign_event(event_json)
            if signed:
                # Publish the signed event
                signed_event = Event.from_json(signed)
                await cast(Any, self).client.send_event(signed_event)
                return True

            return False

        except Exception as e:
            print(f"Failed to send DM: {e}")
            return False

    async def save_admin_key(self, npub: str) -> tuple[bool, str]:
        """
        Request permission from bunker to save admin_npub.

        The bunker acts as a gatekeeper - it must approve before Dumclaw
        can save the admin_npub locally. This prevents prompt injection attacks.

        Args:
            npub: The npub to set as admin (user provides this)

        Returns:
            Tuple of (approved, message)
            - (True, "Approved") if bunker allows the save
            - (False, reason) if bunker denies
        """
        try:
            response = await self._send_request("save_admin_key", [npub])

            if response.result == "approved":
                return True, "Bunker approved admin_npub save"

            return False, response.error or "Bunker denied admin_npub save"

        except Exception as e:
            return False, f"Bunker request failed: {e}"

    async def request_permission(self, action: str, data: str) -> tuple[bool, str]:
        """
        Request generic permission from bunker for a security-sensitive action.

        Args:
            action: Name of the action (e.g., 'add_npub', 'remove_npub')
            data: Data involved in the action

        Returns:
            Tuple of (approved, message)
        """
        try:
            response = await self._send_request("request_permission", [action, data])

            if response.result == "approved":
                return True, "Bunker approved"

            return False, response.error or "Bunker denied"

        except Exception as e:
            return False, f"Bunker request failed: {e}"

    async def disconnect(self) -> None:
        """Disconnect from relays."""
        if self._ws:
            await self._ws.close()
            self._ws = None
        self._connected = False

    @property
    def user_pubkey(self) -> str | None:
        """Get the user's public key (from get_public_key)."""
        return self._user_pubkey


async def connect_to_bunker(
    bunker_pubkey: str, passphrase: str | None = None, relays: list[str] | None = None
) -> Nip46Client | None:
    """
    Connect to a NIP-46 bunker and return a client.

    Args:
        bunker_pubkey: The bunker's public key (hex)
        passphrase: Optional passphrase/secret for auth (used for Paste URI flow)
        relays: List of relay URLs (user-specified)

    Returns:
        Nip46Client if connection successful, None otherwise
    """
    # Load config
    from ..config import Config

    config = Config.load()

    # Load saved client keys from config (ensure_keys() created them at startup)
    saved_nsec = config.get("signing.client_nsec")

    if saved_nsec:
        local_keys = Keys.parse(saved_nsec)
    else:
        local_keys = Keys.generate()
        new_nsec = local_keys.secret_key().to_hex()
        new_npub = local_keys.public_key().to_hex()
        config.set("signing.client_nsec", new_nsec)
        config.save()
        CLIENT_KEYS_FILE.write_text(json.dumps({"client_nsec": new_nsec, "client_npub": new_npub}))

    # Get relays to use - CRITICAL for reconnection
    all_relays = set()

    # For QR flow reconnection: use CLIENT's relays AND bunker's relays
    if saved_nsec:
        saved_relays = config.get("signing.relays")
        if saved_relays:
            if isinstance(saved_relays, str):
                try:
                    client_relays = json.loads(saved_relays)
                except json.JSONDecodeError:
                    client_relays = None
            elif isinstance(saved_relays, list):
                client_relays = saved_relays
            else:
                client_relays = None

            if client_relays and isinstance(client_relays, list):
                for r in client_relays:
                    if isinstance(r, str):
                        all_relays.add(r.rstrip("/"))

        # Add bunker's relays from URI for reconnection
        nip46_uri = config.get("signing.nip46_uri")
        if nip46_uri:
            parsed = parse_bunker_uri(nip46_uri)
            if parsed and parsed.get("relays"):
                for r in parsed["relays"]:
                    all_relays.add(r.rstrip("/") if isinstance(r, str) else r)

    # Add user-specified relays (handle both string JSON and list)
    if relays:
        if isinstance(relays, str):
            try:
                relays = json.loads(relays)
            except json.JSONDecodeError:
                relays = None
        if relays and isinstance(relays, list):
            for r in relays:
                if isinstance(r, str):
                    all_relays.add(r.rstrip("/"))

    # Add relays from bunker URI (for Paste URI flow when no client keys)
    nip46_uri = config.get("signing.nip46_uri")
    if nip46_uri and not saved_nsec:
        parsed = parse_bunker_uri(nip46_uri)
        if parsed and parsed.get("relays"):
            for r in parsed["relays"]:
                all_relays.add(r.rstrip("/") if isinstance(r, str) else r)

    # Add default relays as fallback
    for r in NIP46_RELAYS:
        all_relays.add(r.rstrip("/") if isinstance(r, str) else r)

    relay_list = list(all_relays)

    # Always send secret if available - needed for session establishment
    send_secret = passphrase

    client = Nip46Client(bunker_pubkey, local_keys, relay_list)

    # Connect to bunker
    connected = await client.connect(send_secret)
    if not connected:
        print("Failed to connect to bunker")
        await cast(Any, client).disconnect()
        return None

    # Get user's actual public key (optional - session is established without it)
    try:
        user_pubkey = await client.get_public_key()
        if user_pubkey:
            print(f"Connected to bunker. User pubkey: {user_pubkey[:16]}...")
            # Save user_pubkey to config for persistence (critical for session restoration)
            config.set("signing.user_pubkey", user_pubkey)
            # Also save as agent.npub so UI shows Dumclaw's correct identity
            config.set("agent.npub", user_pubkey)
            config.save()
    except Exception as e:
        print(f"Could not get user pubkey: {e} - continuing anyway")
        user_pubkey = None

    return client


_bunker_client: Nip46Client | None = None


def get_bunker_client() -> Nip46Client | None:
    """Get cached bunker client if connected."""
    global _bunker_client
    if _bunker_client and _bunker_client._connected:
        return _bunker_client
    return None


async def create_bunker_client() -> Nip46Client | None:
    """Create/reconnect using saved config values."""
    global _bunker_client

    if _bunker_client and _bunker_client._connected:
        return _bunker_client

    from ..config import Config

    config = Config.load()

    bunker_pubkey = config.get("signing.bunker_pubkey")
    bunker_secret = config.get("signing.bunker_secret")
    relays = config.get("signing.relays")

    if not bunker_pubkey:
        return None

    _bunker_client = await connect_to_bunker(bunker_pubkey, bunker_secret, relays)
    return _bunker_client


async def close_bunker_client() -> None:
    """Close connection on app shutdown."""
    global _bunker_client
    if _bunker_client:
        await _bunker_client.disconnect()
        _bunker_client = None
