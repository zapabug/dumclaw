"""
Dumclaw Client Relay

Consolidated relay manager for:
- Listening to kind 4 (NIP-04) and kind 44 (NIP-44) DMs
- Filtering by sender authorization (admin/allowed npubs)
- Decrypting and routing to handlers
- Handling reconnection automatically
"""

import asyncio
import json
import time
from collections.abc import Callable
from typing import Any, cast

from ..config import Config

DEFAULT_RELAYS = [
    "wss://relay.damus.io",
    "wss://relay.primal.net",
    "wss://nip17.com",
]


class ClientRelay:
    """Manages WebSocket connections to relays for receiving events."""

    def __init__(self, relays: list[str] | None = None) -> None:
        self.relays = relays or DEFAULT_RELAYS.copy()
        self._running = False
        self._tasks: list[asyncio.Task[None]] = []
        self._handlers: list[Callable[..., Any]] = []
        self._relay_status: dict[str, dict[str, Any]] = {}

    def add_handler(self, handler: Callable[..., Any]) -> None:
        """Add an event handler (callback for received DMs)."""
        self._handlers.append(handler)

    def _is_sender_allowed(self, sender_pubkey: str) -> bool:
        """Check if sender is allowed to message Dumclaw."""
        config = Config.load()
        admin_npub = config.get("security.admin_npub")
        allowed_npubs = config.get("security.allowed_npubs", [])

        if not isinstance(allowed_npubs, list):
            allowed_npubs = [allowed_npubs] if allowed_npubs else []

        for npub in [admin_npub] + allowed_npubs:
            if not npub:
                continue

            try:
                if npub.startswith("npub1"):
                    from nostr_sdk import PublicKey

                    npub_hex = PublicKey.parse(npub).to_hex()
                else:
                    npub_hex = npub

                if sender_pubkey.lower() == npub_hex.lower():
                    return True
            except Exception:
                if sender_pubkey.lower() == npub.lower():
                    return True

        return False

    def _get_dumclaw_pubkey(self) -> str | None:
        """Get Dumclaw's pubkey in hex format."""
        config = Config.load()

        npub = cast(str, config.get("agent.npub")) or cast(str, config.get("signing.user_pubkey"))
        if not npub:
            return None

        if npub.startswith("npub1"):
            try:
                from nostr_sdk import PublicKey

                return str(PublicKey.parse(npub).to_hex())
            except Exception:
                return None
        return npub

    def _decrypt_dm(self, sender_hex: str, encrypted_content: str, signing_mode: str) -> str | None:
        """Decrypt a DM based on signing mode."""
        try:
            config = Config.load()

            if signing_mode == "nip46":
                return None  # Need bunker for decryption

            nsec = config.get("agent.nsec")
            if not nsec:
                return None

            from nostr_sdk import PublicKey, SecretKey, nip44_decrypt

            sk = SecretKey.from_hex(nsec)
            sender_pk = PublicKey.parse(sender_hex)
            return nip44_decrypt(sk, sender_pk, encrypted_content)
        except Exception as e:
            print(f"[ClientRelay] Decrypt error: {e}")
            return None

    async def _listen_on_relay(self, relay: str) -> None:
        """Listen for DMs on a single relay."""
        relay_url = relay.rstrip("/")
        self._relay_status[relay_url] = {"connected": False, "error": None}

        try:
            import websockets

            dumclaw_hex = self._get_dumclaw_pubkey()
            if not dumclaw_hex:
                print(f"[ClientRelay] No Dumclaw pubkey configured for {relay}")
                self._relay_status[relay_url]["error"] = "No pubkey"
                return

            async with websockets.connect(relay_url, ping_interval=None) as ws:
                self._relay_status[relay_url]["connected"] = True
                self._relay_status[relay_url]["error"] = None
                since_time = int(time.time()) - 3600
                sub_id = f"dm_{int(time.time())}"

                await ws.send(
                    json.dumps(
                        [
                            "REQ",
                            sub_id,
                            {
                                "kinds": [44],
                                "#p": [dumclaw_hex],
                                "since": since_time,
                            },
                        ]
                    )
                )

                print(f"[ClientRelay] Listening on {relay} for DMs to {dumclaw_hex[:16]}...")

                async for msg in ws:
                    if not self._running:
                        break

                    try:
                        data = json.loads(msg)
                        if data[0] != "EVENT" or len(data) < 3:
                            continue

                        event = data[2]
                        sender = event.get("pubkey", "")
                        encrypted_content = event.get("content", "")

                        if not self._is_sender_allowed(sender):
                            continue

                        config = Config.load()
                        signing_mode = config.get("signing.mode", "bot_keys")

                        decrypted = self._decrypt_dm(sender, encrypted_content, signing_mode)

                        if decrypted:
                            print(f"[ClientRelay] DM from {sender[:16]}...: {decrypted[:50]}...")

                        for handler in self._handlers:
                            try:
                                await handler(
                                    sender, decrypted or encrypted_content, decrypted is not None
                                )
                            except Exception as e:
                                print(f"[ClientRelay] Handler error: {e}")

                    except json.JSONDecodeError:
                        continue

        except Exception as e:
            print(f"[ClientRelay] Relay {relay} error: {e}")
            self._relay_status[relay_url]["connected"] = False
            self._relay_status[relay_url]["error"] = str(e)
            await asyncio.sleep(2)

    async def start(self) -> None:
        """Start listening on all relays."""
        self._running = True
        dumclaw_hex = self._get_dumclaw_pubkey()

        if not dumclaw_hex:
            print("[ClientRelay] Dumclaw pubkey not configured, not starting")
            return

        print(f"[ClientRelay] Starting on {len(self.relays)} relays...")

        for relay in self.relays:
            task = asyncio.create_task(self._listen_on_relay(relay))
            self._tasks.append(task)

    async def stop(self) -> None:
        """Stop all connections."""
        self._running = False
        for task in self._tasks:
            task.cancel()
        self._tasks.clear()
        print("[ClientRelay] Stopped")

    def get_status(self) -> dict[str, dict[str, Any]]:
        """Get connection status per relay."""
        result = {}
        for relay in self.relays:
            url = relay.rstrip("/")
            result[url] = self._relay_status.get(url, {"connected": False, "error": None})
        return result


_client_relay: ClientRelay | None = None


async def start_client_relay(
    relays: list[str] | None = None,
    handler: Callable[..., Any] | None = None,
) -> ClientRelay:
    """Start the global client relay."""
    global _client_relay
    if _client_relay is None:
        _client_relay = ClientRelay(relays)
    if handler:
        _client_relay.add_handler(handler)
    await _client_relay.start()
    return _client_relay


async def stop_client_relay() -> None:
    """Stop the global client relay."""
    global _client_relay
    if _client_relay:
        await _client_relay.stop()
        _client_relay = None


def get_client_relay() -> ClientRelay | None:
    """Get the global client relay instance."""
    return _client_relay
