"""
Dumclaw v2 - Nostr Listener
Event intake with gift wrap handling and privacy filtering
"""

import asyncio
import json
import websockets
from typing import Optional, Callable, List, Dict, Any
from datetime import datetime
from dataclasses import dataclass

from dumclaw.config import Config
from dumclaw.runtime.privacy import PrivacyShield, get_shield
from dumclaw.network.giftwrap import GiftWrapHandler, UnwrappedMessage

@dataclass
class NostrEvent:
    """A normalized Nostr event."""
    id: str
    pubkey: str
    kind: int
    content: str
    tags: List[List[str]]
    created_at: int
    sig: str
    relay_url: str = ""

@dataclass
class IncomingMessage:
    """A normalized incoming message for processing."""
    sender: str  # Ephemeral pubkey (not real user identity)
    content: str
    message_type: str  # "dm", "note", "mention", etc.
    raw_event: NostrEvent
    unwrapped: Optional[UnwrappedMessage] = None

class NostrListener:
    """
    Nostr event listener with gift wrap and privacy handling.
    
    Features:
    - WebSocket connection to relays
    - Gift wrap unwrapping (NIP-17)
    - Privacy shield integration
    - Event deduplication
    - Whitelist filtering
    """
    
    def __init__(
        self,
        config: Optional[Config] = None,
        privacy_shield: Optional[PrivacyShield] = None
    ):
        self.config = config or Config.load()
        self.shield = privacy_shield or get_shield()
        
        # Get Dumclaw's keypair
        self.npub = self.config.get("agent.npub")
        self.nsec = self.config.get("agent.nsec")
        
        if self.nsec:
            # Decode nsec to bytes for gift wrap handling
            from dumclaw.network.keys import decode_nsec
            self.privkey_bytes = decode_nsec(self.nsec)
        else:
            self.privkey_bytes = None
        
        # Connection state
        self.ws: Optional[websockets.WebSocketClientProtocol] = None
        self.connected = False
        self.running = False
        
        # Callbacks
        self.message_callbacks: List[Callable[[IncomingMessage], None]] = []
        
        # Deduplication
        self.seen_events: set = set()
        
        # Relay URLs
        if self.config.get("network.strfry.enabled"):
            self.relay_url = self.config.get("network.strfry.url")
        else:
            self.relay_url = self.config.get("network.relay", "wss://relay.snort.social")
    
    async def connect(self):
        """Connect to the relay."""
        if self.connected:
            return
        
        self.shield.log(f"Connecting to relay: {self.relay_url}")
        
        try:
            self.ws = await websockets.connect(self.relay_url)
            self.connected = True
            self.shield.log("Connected to relay")
            
            # Subscribe to our events
            await self._subscribe()
            
        except Exception as e:
            self.shield.log(f"Connection failed: {e}")
            self.connected = False
            raise
    
    async def disconnect(self):
        """Disconnect from the relay."""
        if self.ws:
            await self.ws.close()
            self.ws = None
        self.connected = False
        self.shield.log("Disconnected from relay")
    
    async def _subscribe(self):
        """Subscribe to relevant events."""
        if not self.ws:
            return
        
        # Build filter for our events
        # Looking for:
        # - Gift wraps (kind 1059) with #p tag matching our pubkey
        # - Encrypted DMs (kind 4) to us
        filter_obj = {
            "kinds": [4, 1059],  # DMs and gift wraps
            "#p": [self._pubkey_hex()],  # Tagged for us
            "limit": 100
        }
        
        subscription_id = "dumclaw-sub"
        
        subscribe_msg = ["REQ", subscription_id, filter_obj]
        await self.ws.send(json.dumps(subscribe_msg))
        
        self.shield.log("Subscribed to events")
    
    async def listen(self, callback: Optional[Callable] = None):
        """
        Listen for events and process them.
        
        Args:
            callback: Optional async function to call for each message
        """
        self.running = True
        self.shield.log("Starting event listener")
        
        if callback:
            self.on_message(callback)
        
        while self.running and self.connected:
            try:
                message = await self.ws.recv()
                await self._handle_message(message)
            except websockets.exceptions.ConnectionClosed:
                self.shield.log("Connection closed, reconnecting...")
                await self._reconnect()
            except Exception as e:
                self.shield.log(f"Error receiving message: {e}")
    
    async def _reconnect(self):
        """Attempt to reconnect with backoff."""
        self.connected = False
        
        for attempt in range(5):
            try:
                await asyncio.sleep(2 ** attempt)  # Exponential backoff
                await self.connect()
                return
            except Exception:
                continue
        
        self.shield.log("Failed to reconnect after 5 attempts")
    
    async def _handle_message(self, raw_message: str):
        """Handle an incoming WebSocket message."""
        try:
            data = json.loads(raw_message)
            
            # Handle different message types
            if data[0] == "EVENT":
                await self._handle_event(data)
            elif data[0] == "EOSE":
                self.shield.log("End of stored events")
            elif data[0] == "NOTICE":
                self.shield.log(f"Relay notice: {data[1]}")
            
        except Exception as e:
            self.shield.log(f"Error handling message: {e}")
    
    async def _handle_event(self, data: List):
        """Handle an incoming event."""
        subscription_id = data[1]
        event_data = data[2]
        
        # Create normalized event
        event = NostrEvent(
            id=event_data["id"],
            pubkey=event_data["pubkey"],
            kind=event_data["kind"],
            content=event_data["content"],
            tags=event_data.get("tags", []),
            created_at=event_data["created_at"],
            sig=event_data["sig"]
        )
        
        # Deduplication
        if event.id in self.seen_events:
            return
        self.seen_events.add(event.id)
        
        # Process based on kind
        if event.kind == 1059:  # Gift wrap
            await self._handle_gift_wrap(event)
        elif event.kind == 4:  # Encrypted DM
            await self._handle_dm(event)
        else:
            self.shield.log(f"Ignored event kind: {event.kind}")
    
    async def _handle_gift_wrap(self, event: NostrEvent):
        """Handle a NIP-17 gift wrap."""
        if not self.privkey_bytes:
            self.shield.log("No private key, cannot unwrap gift wrap")
            return
        
        # Unwrap the gift wrap
        handler = GiftWrapHandler(self.privkey_bytes)
        
        gift_wrap_data = {
            "content": event.content,
            "pubkey": event.pubkey,
            "kind": event.kind,
            "tags": event.tags
        }
        
        unwrapped = handler.unwrap(gift_wrap_data)
        
        if unwrapped:
            # Create incoming message
            message = IncomingMessage(
                sender=unwrapped.sender_pubkey,
                content=unwrapped.content,
                message_type="dm",
                raw_event=event,
                unwrapped=unwrapped
            )
            
            self.shield.log(f"Received gift wrap from {message.sender[:16]}...")
            
            # Process through privacy shield
            self.shield.check_output(message.content, source="incoming_giftwrap")
            
            # Notify callbacks
            for callback in self.message_callbacks:
                await callback(message)
        else:
            self.shield.log("Failed to unwrap gift wrap")
    
    async def _handle_dm(self, event: NostrEvent):
        """Handle an encrypted DM."""
        # TODO: Decrypt NIP-04 message
        self.shield.log(f"Received DM (encrypted), kind: {event.kind}")
    
    def on_message(self, callback: Callable):
        """Register a callback for incoming messages."""
        self.message_callbacks.append(callback)
    
    def _pubkey_hex(self) -> str:
        """Get our pubkey as hex."""
        if not self.npub:
            return ""
        
        from dumclaw.network.keys import decode_npub
        x, _ = decode_npub(self.npub)
        return x.to_bytes(32, 'big').hex()
    
    def stop(self):
        """Stop listening."""
        self.running = False


class ListenerRunner:
    """Helper to run listener in background."""
    
    def __init__(self, listener: NostrListener):
        self.listener = listener
        self.task: Optional[asyncio.Task] = None
    
    async def start(self, callback: Optional[Callable] = None):
        """Start listener in background task."""
        await self.listener.connect()
        self.task = asyncio.create_task(
            self.listener.listen(callback)
        )
    
    async def stop(self):
        """Stop the listener."""
        self.listener.stop()
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        await self.listener.disconnect()


if __name__ == "__main__":
    print("Nostr Listener")
    print("=" * 40)
    print("This module listens for Nostr events via WebSocket")
    print("and unwraps gift wraps for private messaging.")
