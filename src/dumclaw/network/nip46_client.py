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

from nostr_sdk import (
    Client,
    Event,
    Keys,
    Kind,
    Nip44Version,
    PublicKey,
    nip44_decrypt,
    nip44_encrypt,
)

NIP46_KIND = 24133
NIP46_RELAYS = ["wss://relay.damus.io", "wss://relay.primal.net", "wss://nip17.com"]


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
        self.client = Client()
        self._connected = False
        self._user_pubkey: str | None = None
        self._pending_requests: dict[str, asyncio.Future] = {}

    async def connect(self, passphrase: str | None = None) -> bool:
        """
        Connect to bunker using NIP-46 protocol.

        Args:
            passphrase: Optional passphrase for auth (QR flow uses secret)

        Returns:
            True if connection successful (ack received)
        """
        try:
            for relay in self.relays:
                await self.client.add_relay(relay)
            await self.client.connect()
            self._connected = True

            # Send connect request
            # For QR flow: params = [temp_pubkey_hex]
            # No secret needed - passphrase proves ownership of temp keypair
            temp_hex = self.temp_pubkey.to_hex()

            if passphrase:
                params = [temp_hex, passphrase]
            else:
                params = [temp_hex]

            response = await self._send_request("connect", params)

            # Check for ack
            if response.result == "ack":
                return True
            elif response.error:
                print(f"Bunker connect error: {response.error}")
                return False

            return False

        except Exception as e:
            print(f"Failed to connect: {e}")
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

    async def _send_request(self, method: str, params: list) -> NIP46Response:
        """Send a NIP-46 request and wait for response."""
        if not self._connected:
            await self.connect()

        request_id = str(uuid.uuid4())

        # Encrypt request using NIP-44
        request_data = {"id": request_id, "method": method, "params": params}
        encrypted = nip44_encrypt(
            self.local_keys.secret_key(),
            self.bunker_pubkey,
            json.dumps(request_data),
            Nip44Version.V2,
        )

        # Create and sign kind 24133 event
        # For QR flow: subscribe with #p tag, but event has no p tag initially
        event = Event(
            pubkey=self.temp_pubkey,
            kind=Kind(NIP46_KIND),
            tags=[["p", self.bunker_pubkey.to_hex()]],
            content=encrypted,
        )
        self.local_keys.sign_event(event)

        # Create future for response
        future = asyncio.Future()
        self._pending_requests[request_id] = future

        await self.client.send_event(event)

        try:
            result = await asyncio.wait_for(future, timeout=30)
            return result
        except TimeoutError:
            return NIP46Response(id=request_id, result=None, error="Timeout")

    async def _handle_response(self, event: Event):
        """Handle incoming NIP-46 response event."""
        try:
            # Decrypt response (nip44_decrypt only takes 3 args)
            decrypted = nip44_decrypt(
                self.local_keys.secret_key(),
                PublicKey.parse(event.pubkey()),
                event.content(),
            )
            data = json.loads(decrypted)

            response = NIP46Response(
                id=data.get("id", ""),
                result=data.get("result"),
                error=data.get("error"),
            )

            # Complete the pending future
            future = self._pending_requests.get(response.id)
            if future and not future.done():
                future.set_result(response)

        except Exception as e:
            print(f"Error handling response: {e}")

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
                await self.client.send_event(signed_event)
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

    async def disconnect(self):
        """Disconnect from relays."""
        if self._connected:
            await self.client.disconnect()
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
        passphrase: Optional passphrase/secret for auth
        relays: List of relay URLs

    Returns:
        Nip46Client if connection successful, None otherwise
    """
    # Generate temp keypair for this session
    local_keys = Keys.generate()

    client = Nip46Client(bunker_pubkey, local_keys, relays)

    # Connect to bunker
    connected = await client.connect(passphrase)
    if not connected:
        print("Failed to connect to bunker")
        await client.disconnect()
        return None

    # Get user's actual public key
    user_pubkey = await client.get_public_key()
    if not user_pubkey:
        print("Failed to get user public key from bunker")
        await client.disconnect()
        return None

    print(f"Connected to bunker. User pubkey: {user_pubkey[:16]}...")

    return client
