"""
Dumclaw Relay Manager

Maintains persistent WebSocket connections to relays for receiving events.
Subscribes to kind 4 DMs and filters by sender authorization.
"""

import asyncio
import json
import time
from typing import Callable

from ..config import Config


class RelayConnection:
    """Manages a single relay connection."""

    def __init__(self, url: str, subscriptions: dict):
        self.url = url
        self.subscriptions = subscriptions  # {sub_id: filter}
        self.ws = None
        self._running = False
        self._task: asyncio.Task | None = None
        self._connected = False
        self._error: str | None = None

    async def connect(self, handler: Callable[[dict], None]):
        """Connect to relay and subscribe to events."""
        import websockets

        self._running = True
        relay_url = self.url.rstrip("/")

        while self._running:
            try:
                async with websockets.connect(relay_url, ping_interval=None) as ws:
                    self.ws = ws
                    self._connected = True
                    self._error = None
                    print(f"[Relay] Connected to {relay_url}")

                    # Send subscriptions
                    for sub_id, filter_spec in self.subscriptions.items():
                        await ws.send(json.dumps(["REQ", sub_id, filter_spec]))
                        print(f"[Relay] Subscribed to {sub_id} on {relay_url}")

                    # Listen for events
                    async for msg in ws:
                        try:
                            data = json.loads(msg)
                            if data[0] == "EVENT" and len(data) >= 3:
                                event = data[2]
                                # Get subscription ID
                                sub_id = data[1]
                                await handler(event, sub_id, self.url)
                        except json.JSONDecodeError:
                            continue

            except Exception as e:
                print(f"[Relay] {relay_url} error: {e}")
                self._connected = False
                self._error = str(e)
                await asyncio.sleep(2)  # Reconnect delay

    def disconnect(self):
        """Disconnect from relay."""
        self._running = False
        if self.ws:
            asyncio.create_task(self.ws.close())


class RelayManager:
    """Manages connections to multiple relays."""

    def __init__(self):
        self._connections: dict[str, RelayConnection] = {}
        self._handlers: list[Callable] = []

    def add_handler(self, handler: Callable):
        """Add an event handler."""
        self._handlers.append(handler)

    async def handle_event(self, event: dict, sub_id: str, relay: str):
        """Handle received event."""
        for handler in self._handlers:
            try:
                await handler(event, sub_id, relay)
            except Exception as e:
                print(f"[RelayManager] Handler error: {e}")

    def get_relays_for_dm(self) -> list[dict]:
        """Get relay list for DM subscriptions."""
        config = Config.load()
        dumclaw_npub = self._get_dumclaw_hex()
        if not dumclaw_npub:
            return []

        return [
            {
                "kinds": [4],  # Encrypted DMs
                "#p": [dumclaw_npub],  # Tagged with Dumclaw's pubkey
                "since": int(time.time()) - 3600,  # Last hour
            }
        ]

    def _get_dumclaw_hex(self) -> str | None:
        """Get Dumclaw's pubkey in hex format."""
        config = Config.load()

        # Try agent.npub
        npub = config.get("agent.npub")
        if not npub:
            npub = config.get("signing.user_pubkey")

        if not npub:
            return None

        # Convert to hex if npub format
        if npub.startswith("npub1"):
            try:
                from nostr_sdk import PublicKey

                return PublicKey.from_bech32(npub).to_hex()
            except Exception:
                return None

        return npub

    async def start(self):
        """Start connections to all configured relays."""
        config = Config.load()

        # Get relays from config
        network_relays = config.get("network.relays", [])
        signing_relays = config.get("signing.relays", [])
        nip46_relays = config.get("signing.nip46_relays", [])

        # Parse relays
        all_relays = set()

        for relays_str in [network_relays, signing_relays, nip46_relays]:
            if isinstance(relays_str, str):
                try:
                    relays_str = json.loads(relays_str)
                except json.JSONDecodeError:
                    pass
            if isinstance(relays_str, list):
                for r in relays_str:
                    if isinstance(r, str):
                        all_relays.add(r.rstrip("/"))

        # Add default relays if nothing configured
        if not all_relays:
            all_relays.update(
                [
                    "wss://relay.damus.io",
                    "wss://relay.primal.net",
                    "wss://nip17.com",
                ]
            )

        # Get DM subscription filters
        dm_filters = self.get_relays_for_dm()
        if not dm_filters:
            print("[RelayManager] No Dumclaw npub configured, not starting DM listener")
            return

        print(f"[RelayManager] Starting on {len(all_relays)} relays")

        # Create connections
        for relay in all_relays:
            sub_id = f"dm_{relay.replace('wss://', '').replace('.', '_')}"
            conn = RelayConnection(relay, {sub_id: dm_filters[0]})
            self._connections[relay] = conn
            conn._task = asyncio.create_task(conn.connect(self.handle_event))

    async def stop(self):
        """Stop all connections."""
        for conn in self._connections.values():
            conn.disconnect()
        self._connections.clear()
        print("[RelayManager] Stopped")

    def get_status(self) -> dict[str, dict]:
        """Get status of all relay connections."""
        status = {}
        for url, conn in self._connections.items():
            status[url] = {
                "connected": conn._connected,
                "error": conn._error,
            }
        return status


# Global manager instance
_manager: RelayManager | None = None


async def start_relay_manager() -> RelayManager:
    """Start the global relay manager."""
    global _manager
    if _manager is None:
        _manager = RelayManager()
    await _manager.start()
    return _manager


async def stop_relay_manager():
    """Stop the global relay manager."""
    global _manager
    if _manager:
        await _manager.stop()
        _manager = None
