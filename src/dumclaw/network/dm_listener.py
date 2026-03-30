"""
Dumclaw DM Listener

Listens for incoming DMs (kind 4) addressed to Dumclaw and filters by sender.
Only processes DMs from admin_npub or allowed_npubs.
"""

import asyncio
import json
import time
from collections.abc import Callable

from ..config import Config


class DMListener:
    """Listen for DMs and filter by sender."""

    def __init__(self, relays: list[str] | None = None):
        self.relays = relays or [
            "wss://relay.damus.io",
            "wss://relay.primal.net",
            "wss://nip17.com",
        ]
        self._running = False
        self._tasks: list[asyncio.Task] = []

    def _is_sender_allowed(self, sender_pubkey: str) -> bool:
        """Check if sender is allowed to message Dumclaw."""
        config = Config.load()

        admin_npub = config.get("security.admin_npub")
        if admin_npub:
            # Normalize admin_npub
            if admin_npub.startswith("npub1"):
                try:
                    from nostr_sdk import PublicKey

                    admin_hex = PublicKey.from_bech32(admin_npub).to_hex()
                    if sender_pubkey.lower() == admin_hex.lower():
                        return True
                except Exception:
                    pass
            elif sender_pubkey.lower() == admin_npub.lower():
                return True

        allowed_npubs = config.get("security.allowed_npubs", [])
        for npub in allowed_npubs:
            if npub.startswith("npub1"):
                try:
                    from nostr_sdk import PublicKey

                    hex_pk = PublicKey.from_bech32(npub).to_hex()
                    if sender_pubkey.lower() == hex_pk.lower():
                        return True
                except Exception:
                    pass
            elif sender_pubkey.lower() == npub.lower():
                return True

        return False

    def _get_dumclaw_npub(self) -> str | None:
        """Get Dumclaw's npub (hex format)."""
        config = Config.load()

        # Try agent.npub first
        npub = config.get("agent.npub")
        if not npub:
            # Try signing.user_pubkey for nip46 mode
            npub = config.get("signing.user_pubkey")

        if not npub:
            return None

        # Normalize to hex
        if npub.startswith("npub1"):
            try:
                from nostr_sdk import PublicKey

                return PublicKey.from_bech32(npub).to_hex()
            except Exception:
                return None

        return npub

    async def _listen_on_relay(
        self,
        relay: str,
        handler: Callable[[str, str], None],
    ) -> None:
        """Listen for DMs on a single relay."""
        try:
            import websockets

            dumclaw_npub = self._get_dumclaw_npub()
            if not dumclaw_npub:
                print(f"[DM Listener] No Dumclaw npub configured for {relay}")
                return

            relay_url = relay.rstrip("/")
            async with websockets.connect(relay_url, ping_interval=None) as ws:
                # Subscribe to kind 4 DMs addressed to Dumclaw
                since_time = int(time.time()) - 3600  # Last hour
                sub_id = f"dm_{int(time.time())}"

                await ws.send(
                    json.dumps(
                        [
                            "REQ",
                            sub_id,
                            {
                                "kinds": [4],  # Kind 4: encrypted DM
                                "#p": [dumclaw_npub],  # Tagged with Dumclaw's pubkey
                                "since": since_time,
                            },
                        ]
                    )
                )

                print(f"[DM Listener] Listening on {relay} for DMs to {dumclaw_npub[:16]}...")

                async for msg in ws:
                    try:
                        data = json.loads(msg)

                        # Skip EOSE and other non-EVENT messages
                        if data[0] != "EVENT" or len(data) < 3:
                            continue

                        event = data[2]

                        # Get sender from event pubkey
                        sender = event.get("pubkey", "")

                        # Check if sender is allowed
                        if not self._is_sender_allowed(sender):
                            continue

                        # Get the encrypted content
                        encrypted_content = event.get("content", "")

                        # Try to decrypt
                        try:
                            from nostr_sdk import SecretKey, nip04_decrypt

                            # Get our keys
                            config = Config.load()
                            signing_mode = config.get("signing.mode", "bot_keys")

                            if signing_mode == "nip46":
                                # For nip46 mode, we need to use the bunker to decrypt
                                # This would require calling bunker.nip04_decrypt()
                                # For now, skip decryption in nip46 mode
                                print(
                                    f"[DM Listener] DM from allowed sender {sender[:16]}... (nip46 mode - manual decrypt needed)"
                                )
                            else:
                                # Bot keys mode - use stored nsec
                                nsec = config.get("agent.nsec")
                                if nsec:
                                    sk = SecretKey.from_hex(nsec)
                                    decrypted = nip04_decrypt(sk, sender, encrypted_content)
                                    print(
                                        f"[DM Listener] DM from {sender[:16]}...: {decrypted[:100]}..."
                                    )
                                    await handler(sender, decrypted)

                        except Exception as e:
                            print(f"[DM Listener] Decrypt error: {e}")

                    except json.JSONDecodeError:
                        continue

        except Exception as e:
            print(f"[DM Listener] Relay {relay} error: {e}")

    async def start(self, handler: Callable[[str, str], None]) -> None:
        """Start listening for DMs on all relays."""
        self._running = True

        dumclaw_npub = self._get_dumclaw_npub()
        if not dumclaw_npub:
            print("[DM Listener] Dumclaw npub not configured, not starting")
            return

        print(f"[DM Listener] Starting on {len(self.relays)} relays...")

        # Start listening on all relays
        for relay in self.relays:
            task = asyncio.create_task(self._listen_on_relay(relay, handler))
            self._tasks.append(task)

    async def stop(self) -> None:
        """Stop listening for DMs."""
        self._running = False
        for task in self._tasks:
            task.cancel()
        self._tasks.clear()
        print("[DM Listener] Stopped")


# Global listener instance
_listener: DMListener | None = None


async def start_dm_listener(handler: Callable[[str, str], None]) -> None:
    """Start the global DM listener."""
    global _listener
    if _listener is None:
        _listener = DMListener()
    await _listener.start(handler)


async def stop_dm_listener() -> None:
    """Stop the global DM listener."""
    global _listener
    if _listener:
        await _listener.stop()
        _listener = None
