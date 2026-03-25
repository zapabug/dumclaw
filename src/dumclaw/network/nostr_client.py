"""
Dumclaw v2 - Nostr Client
Unified Nostr handling with nostr-sdk and user-choice signing modes.

Supports:
- Bot-owned keys (autonomous signing)
- NIP-46 remote signer (user-controlled signing)
- Multi-relay publishing for redundancy
"""

import asyncio
import json
from typing import Optional, List, Callable, Dict, Any
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

try:
    from nostr_sdk import (
        Keys, EventBuilder, SecretKey, Kind,
        PublicKey, RelayUrl, Client,
        nip44_encrypt, nip44_decrypt, Timestamp,
        Nip44Version, Tag
    )
    NOSTR_SDK_AVAILABLE = True
    NIP44_AVAILABLE = True
except ImportError:
    NOSTR_SDK_AVAILABLE = False
    NIP44_AVAILABLE = False

from dumclaw.config import Config

BOLD = "\033[1m"
RESET = "\033[0m"

# Default relays for redundancy
DEFAULT_RELAYS = [
    "wss://relay.dumstr.net",
    "wss://relay.snort.social",
    "wss://nos.lol",
    "wss://relay.nostr.band",
]


class SigningMode(Enum):
    """Nostr signing modes."""
    BOT_KEYS = "bot_keys"  # Bot owns and manages its own nsec
    NIP46 = "nip46"       # Remote signer via NIP-46 protocol


@dataclass
class SignedEvent:
    """Signed Nostr event ready for relay publication."""
    id: str
    pubkey: str
    kind: int
    content: str
    tags: List[List[str]]
    created_at: int
    sig: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for relay transmission."""
        return {
            "id": self.id,
            "pubkey": self.pubkey,
            "kind": self.kind,
            "content": self.content,
            "tags": self.tags,
            "created_at": self.created_at,
            "sig": self.sig
        }


@dataclass 
class NostrMessage:
    """Normalized incoming Nostr message."""
    sender: str
    content: str
    message_type: str  # "dm", "note", "mention"
    raw_event: Dict
    timestamp: datetime = field(default_factory=datetime.now)


class NostrClientError(Exception):
    """Nostr client errors."""
    pass


class NostrClient:
    """
    Nostr client with nostr-sdk for proper event signing.
    
    Supports two signing modes:
    - BOT_KEYS: Bot generates and stores its own nsec
    - NIP46: Bot has no keys, delegates signing to user's NIP-46 wallet
    
    Usage:
        client = NostrClient()
        client.generate_keys()  # or load_keys(nsec)
        
        event = await client.create_text_note("Hello!")
        await client.publish(event, relay_url)
    """
    
    def __init__(
        self,
        signing_mode: SigningMode = SigningMode.BOT_KEYS,
        relay_url: str = "wss://relay.snort.social"
    ):
        if not NOSTR_SDK_AVAILABLE:
            raise NostrClientError(
                "nostr-sdk not installed. Run: pip install nostr-sdk"
            )
        
        self.signing_mode = signing_mode
        self.relay_url = relay_url
        self.keys: Optional[Keys] = None
        self.nip46_signer = None
        self.nip46_pending: Dict[str, asyncio.Future] = {}
        self._config = Config.load()
    
    def generate_keys(self) -> tuple[str, str]:
        """
        Generate new bot keypair.
        
        Returns:
            Tuple of (npub, nsec) bech32 encoded strings
        """
        self.keys = Keys.generate()
        sk = self.keys.secret_key()
        
        npub = str(self.keys.public_key())
        nsec = sk.to_bech32()
        
        return (npub, nsec)
    
    def load_keys(self, nsec: str) -> str:
        """
        Load bot's existing keys from nsec.
        
        Args:
            nsec: nsec bech32 encoded private key
            
        Returns:
            npub (public key) as string
        """
        from dumclaw.network.keys import decode_nsec
        
        try:
            sk_bytes = decode_nsec(nsec)
            sk = SecretKey.from_bytes(bytes(sk_bytes))
            self.keys = Keys(sk)
            return str(self.keys.public_key())
        except Exception as e:
            raise NostrClientError(f"Failed to load keys: {e}")
    
    def load_keys_hex(self, sk_hex: str) -> str:
        """Load keys from hex private key."""
        sk = SecretKey.parse(sk_hex)
        self.keys = Keys(sk)
        return str(self.keys.public_key())
    
    def get_npub(self) -> str:
        """Get bot's public key as hex."""
        if self.keys:
            return self.keys.public_key().to_hex()
        return ""
    
    def get_pubkey_hex(self) -> str:
        """Get public key as hex (32 bytes, no parity)."""
        if self.keys:
            return self.keys.public_key().to_hex()
        return ""
    
    def is_ready(self) -> bool:
        """Check if client is ready to sign."""
        if self.signing_mode == SigningMode.BOT_KEYS:
            return self.keys is not None
        elif self.signing_mode == SigningMode.NIP46:
            return self.nip46_signer is not None and self.nip46_signer.is_connected
        return False
    
    async def connect_bunker(self, bunker_uri: str) -> str:
        """
        Connect to NIP-46 bunker (remote signer).
        
        Args:
            bunker_uri: NIP-46 bunker URI (bunker://... or nostrconnect://...)
            
        Returns:
            Bot's public key as assigned by bunker
        """
        from dumclaw.network.nip46 import Nip46Signer
        
        print(f"{BOLD}[NIP-46]{RESET} Connecting to bunker...")
        print(f"{BOLD}[NIP-46]{RESET} → Please APPROVE connection in your wallet")
        
        # Parse bunker URI
        if bunker_uri.startswith("bunker://"):
            self.nip46_signer = Nip46Signer()
            self.npub = await self.nip46_signer.connect_uri(bunker_uri)
        elif bunker_uri.startswith("nostrconnect://"):
            self.nip46_signer = Nip46Signer()
            self.npub = await self.nip46_signer.connect_uri(bunker_uri)
        else:
            raise NostrClientError(f"Invalid bunker URI: {bunker_uri}")
        
        # Load the keys into our keys object for consistency
        sk_hex = self.nip46_signer._keys.secret_key().to_hex()
        self.keys = Keys(SecretKey.parse(sk_hex))
        
        print(f"{BOLD}[NIP-46]{RESET} ✓ Connected! Bot npub: {self.npub}")
        
        return self.npub
    
    # === Event Creation ===
    
    async def create_text_note(self, content: str, tags: List[List[str]] = None) -> SignedEvent:
        """
        Create a kind:1 text note.
        
        Args:
            content: The note content
            tags: Optional tags like [["e", "event_id"], ["p", "pubkey"]]
            
        Returns:
            SignedEvent ready for publication
        """
        if not self.is_ready():
            raise NostrClientError("Client not initialized. Call generate_keys() or load_keys() first.")
        
        builder = EventBuilder.text_note(content)
        
        if tags:
            for tag in tags:
                builder = builder.tags([tag])
        
        unsigned = builder.build(self.keys.public_key())
        
        if self.signing_mode == SigningMode.BOT_KEYS:
            signed = unsigned.sign_with_keys(self.keys)
            return self._event_to_signed_event(signed)
        else:
            sig = await self._request_remote_signature(unsigned)
            return self._build_signed_event(unsigned, sig)
    
    async def create_dm(
        self,
        recipient_npub: str,
        content: str
    ) -> SignedEvent:
        """
        Create an encrypted kind:4 DM.
        
        Args:
            recipient_npub: Recipient's npub
            content: Message content (will be encrypted)
            
        Returns:
            SignedEvent ready for publication
        """
        if not self.is_ready():
            raise NostrClientError("Client not initialized")
        
        recipient_hex = self._npub_to_hex(recipient_npub)
        recipient = PublicKey.parse(recipient_hex)
        
        sender_sk = self.keys.secret_key()
        
        # Use NIP-44 encryption (NIP-04 is deprecated)
        encrypted = nip44_encrypt(sender_sk, recipient, content, Nip44Version.V2)
        
        # Create kind:4 DM event with encrypted content
        p_tag = Tag.public_key(recipient)
        builder = EventBuilder(Kind(4), encrypted)
        builder_with_tag = builder.tags([p_tag])
        
        unsigned = builder_with_tag.build(self.keys.public_key())
        
        if self.signing_mode == SigningMode.BOT_KEYS:
            signed = unsigned.sign_with_keys(self.keys)
            return self._event_to_signed_event(signed)
        else:
            sig = await self._request_remote_signature(unsigned)
            return self._build_signed_event(unsigned, sig)
    
    async def create_gift_wrap(
        self,
        recipient_npub: str,
        content: str,
        reply_to: str = None
    ) -> dict:
        """
        Create a NIP-17 gift wrap for anonymous messaging.
        
        Signs rumor and seal via NIP-46 bunker if in NIP-46 mode.
        The gift wrap uses an ephemeral key for anonymity.
        
        Args:
            recipient_npub: Recipient's npub or hex pubkey
            content: Message content
            reply_to: Optional event ID to reply to
            
        Returns:
            Gift wrap event dict ready for publishing
        """
        if not self.is_ready():
            raise NostrClientError("Client not initialized")
        
        recipient_hex = recipient_npub
        if recipient_npub.startswith("npub1"):
            recipient_hex = self._npub_to_hex(recipient_npub)
        
        # Use GiftWrapCreator with NIP-46 signer if available
        from dumclaw.network.giftwrap import GiftWrapCreator
        
        creator = GiftWrapCreator(
            keys=self.keys,
            nip46_signer=self.nip46_signer if self.signing_mode == SigningMode.NIP46 else None
        )
        
        return await creator.create_gift_wrap_async(content, recipient_hex, reply_to)
    
    async def publish_gift_wrap(
        self,
        gift_wrap: dict,
        relay_url: str = None
    ) -> bool:
        """
        Publish a gift wrap event to relay(s).
        
        Args:
            gift_wrap: Gift wrap event dict
            relay_url: Single relay URL, or comma-separated list,
                       or None for all DEFAULT_RELAYS
                       
        Returns:
            True if at least one relay acknowledged
        """
        import websockets
        
        if relay_url:
            relays = [r.strip() for r in relay_url.split(",")]
        else:
            relays = DEFAULT_RELAYS
        
        success_count = 0
        
        for relay in relays:
            try:
                async with websockets.connect(relay) as ws:
                    await ws.send(json.dumps(["EVENT", gift_wrap]))
                    
                    response = await asyncio.wait_for(ws.recv(), timeout=10.0)
                    
                    if "OK" in response and "true" in response.lower():
                        success_count += 1
                        print(f"{BOLD}[GiftWrap]{RESET} Published to {relay}")
                    else:
                        print(f"{BOLD}[GiftWrap]{RESET} Failed on {relay}")
                        
            except asyncio.TimeoutError:
                print(f"{BOLD}[GiftWrap]{RESET} Timeout: {relay}")
            except Exception as e:
                print(f"{BOLD}[GiftWrap]{RESET} Error on {relay}: {e}")
        
        return success_count > 0
    
    async def _sign(self, unsigned) -> str:
        """
        Sign an event based on current signing mode.
        
        BOT_KEYS: Sign immediately with stored keys
        NIP46: Request signature from remote signer (blocking)
        """
        if self.signing_mode == SigningMode.BOT_KEYS:
            return unsigned.sign_with_keys(self.keys)
        elif self.signing_mode == SigningMode.NIP46:
            return await self._request_remote_signature(unsigned)
        
        raise NostrClientError(f"Unknown signing mode: {self.signing_mode}")
    
    async def _request_remote_signature(self, unsigned) -> str:
        """
        Request signature from NIP-46 remote signer.
        
        This sends a sign request to the connected user's wallet
        and waits for their approval.
        """
        if not self.nip46_signer:
            raise NostrClientError("NIP-46 signer not connected. Call connect_bunker() first.")
        
        print(f"{BOLD}[NIP-46]{RESET} Signing request sent...")
        print(f"{BOLD}[NIP-46]{RESET} → Please APPROVE signing in your wallet")
        
        try:
            # Convert unsigned event to dict format
            event_json = json.loads(unsigned.as_json())
            event_data = {
                "kind": event_json["kind"],
                "content": event_json["content"],
                "tags": event_json["tags"],
                "created_at": event_json["created_at"]
            }
            
            # Sign using our Nip46Signer
            signed = await self.nip46_signer.sign_event(event_data)
            
            print(f"{BOLD}[NIP-46]{RESET} ✓ Event signed!")
            return signed["sig"]
        except Exception as e:
            raise NostrClientError(f"NIP-46 signing failed: {e}")
    
    def _build_signed_event(self, unsigned, sig: str) -> SignedEvent:
        """Build SignedEvent from unsigned event and signature (for NIP-46)."""
        event_json = json.loads(unsigned.as_json())
        
        return SignedEvent(
            id=event_json["id"],
            pubkey=event_json["pubkey"],
            kind=event_json["kind"],
            content=event_json["content"],
            tags=event_json["tags"],
            created_at=event_json["created_at"],
            sig=sig
        )
    
    def _event_to_signed_event(self, signed_event) -> SignedEvent:
        """Convert nostr_sdk Event to our SignedEvent."""
        event_json = json.loads(signed_event.as_json())
        
        return SignedEvent(
            id=event_json["id"],
            pubkey=event_json["pubkey"],
            kind=event_json["kind"],
            content=event_json["content"],
            tags=event_json["tags"],
            created_at=event_json["created_at"],
            sig=event_json["sig"]
        )
    
    # === Relay Communication ===
    
    async def publish(
        self,
        event: SignedEvent,
        relay_url: str = None
    ) -> bool:
        """
        Publish event to relay(s).
        
        Args:
            event: SignedEvent to publish
            relay_url: Single relay URL, or comma-separated list, 
                      or None for all DEFAULT_RELAYS
            
        Returns:
            True if at least one relay acknowledged, False otherwise
        """
        import websockets
        
        # Determine relays to use
        if relay_url:
            relays = [r.strip() for r in relay_url.split(",")]
        else:
            relays = DEFAULT_RELAYS
        
        event_dict = event.to_dict()
        success_count = 0
        failed = []
        
        for relay in relays:
            try:
                async with websockets.connect(relay) as ws:
                    await ws.send(json.dumps(["EVENT", event_dict]))
                    
                    response = await asyncio.wait_for(ws.recv(), timeout=10.0)
                    
                    if "OK" in response and "true" in response.lower():
                        success_count += 1
                        print(f"{BOLD}[Nostr]{RESET} Published to {relay}")
                    else:
                        failed.append(relay)
                        
            except asyncio.TimeoutError:
                print(f"{BOLD}[Nostr]{RESET} Timeout: {relay}")
                failed.append(relay)
            except Exception as e:
                print(f"{BOLD}[Nostr]{RESET} Error on {relay}: {e}")
                failed.append(relay)
        
        if success_count > 0:
            print(f"{BOLD}[Nostr]{RESET} Event {event.id[:16]}... published to {success_count}/{len(relays)} relays")
            return True
        else:
            print(f"{BOLD}[Nostr]{RESET} Failed to publish to all {len(relays)} relays")
            return False
    
    async def publish_and_wait(
        self,
        event: SignedEvent,
        relay_url: str = None
    ) -> Dict[str, Any]:
        """
        Publish event and return full response.
        
        Returns:
            Dict with 'success' and 'response' keys
        """
        import websockets
        
        relay = relay_url or self.relay_url
        
        try:
            async with websockets.connect(relay) as ws:
                await ws.send(json.dumps(["EVENT", event.to_dict()]))
                
                response_str = await asyncio.wait_for(ws.recv(), timeout=10.0)
                response = json.loads(response_str)
                
                success = "OK" in response and response.get(3, False)
                
                return {
                    "success": success,
                    "response": response,
                    "event_id": event.id
                }
                
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "event_id": event.id
            }
    
    # === Utility ===
    
    def _npub_to_hex(self, npub: str) -> str:
        """Convert npub to hex pubkey."""
        from dumclaw.network.keys import npub_to_hex as _npub_to_hex
        
        if npub.startswith("npub1"):
            return _npub_to_hex(npub)
        elif len(npub) == 64:
            return npub
        else:
            raise NostrClientError(f"Invalid npub format: {npub}")
    
    @staticmethod
    def hex_to_npub(hex_pubkey: str) -> str:
        """Convert hex pubkey to npub."""
        from dumclaw.network.keys import hex_to_npub as _hex_to_npub
        return _hex_to_npub(hex_pubkey)
    
    @staticmethod
    def hex_to_nsec(hex_sk: str) -> str:
        """Convert hex private key to nsec."""
        from dumclaw.network.keys import encode_private_key
        sk_bytes = bytes.fromhex(hex_sk)
        return encode_private_key(sk_bytes)
    
    @staticmethod
    def npub_to_hex(npub: str) -> str:
        """Convert npub to hex pubkey."""
        from dumclaw.network.keys import npub_to_hex as _npub_to_hex
        return _npub_to_hex(npub)


class NostrListener:
    """
    Nostr event listener with gift wrap handling.
    
    Listens for incoming DMs and gift wraps (NIP-17).
    """
    
    def __init__(
        self,
        npub: str,
        privkey_bytes: bytes = None,
        relay_url: str = "wss://relay.snort.social"
    ):
        self.npub = npub
        self.privkey_bytes = privkey_bytes
        self.relay_url = relay_url
        self.running = False
        self.callbacks: List[Callable[[NostrMessage], None]] = []
    
    def on_message(self, callback: Callable[[NostrMessage], None]):
        """Register callback for incoming messages."""
        self.callbacks.append(callback)
    
    async def listen(self):
        """Start listening for events."""
        import websockets
        
        self.running = True
        pubkey_hex = NostrClient.npub_to_hex(self.npub)
        
        async with websockets.connect(self.relay_url) as ws:
            subscribe_msg = [
                "REQ",
                "dumclaw-listener",
                {
                    "kinds": [4, 1059],  # DMs and gift wraps
                    "#p": [pubkey_hex],
                    "limit": 50
                }
            ]
            
            await ws.send(json.dumps(subscribe_msg))
            print(f"{BOLD}[Listener]{RESET} Subscribed to {self.relay_url}")
            
            while self.running:
                try:
                    msg = await asyncio.wait_for(ws.recv(), timeout=30)
                    await self._handle_message(msg)
                except asyncio.TimeoutError:
                    continue
                except websockets.exceptions.ConnectionClosed:
                    print(f"{BOLD}[Listener]{RESET} Connection closed, reconnecting...")
                    await asyncio.sleep(5)
                    break
    
    async def _handle_message(self, raw_msg: str):
        """Handle incoming WebSocket message."""
        try:
            data = json.loads(raw_msg)
            
            if data[0] == "EVENT":
                await self._handle_event(data[1], data[2])
            elif data[0] == "EOSE":
                pass  # End of stored events
            
        except json.JSONDecodeError:
            pass
    
    async def _handle_event(self, subscription: str, event_data: Dict):
        """Handle incoming event."""
        if event_data["kind"] == 1059:  # Gift wrap
            await self._handle_gift_wrap(event_data)
        elif event_data["kind"] == 4:  # DM
            await self._handle_dm(event_data)
    
    async def _handle_gift_wrap(self, event: Dict):
        """Handle NIP-17 gift wrap."""
        if not self.privkey_bytes:
            return
        
        from dumclaw.network.giftwrap import GiftWrapHandler
        
        handler = GiftWrapHandler(self.privkey_bytes)
        
        gift_wrap_data = {
            "content": event["content"],
            "pubkey": event["pubkey"],
            "kind": event["kind"],
            "tags": event.get("tags", [])
        }
        
        unwrapped = handler.unwrap(gift_wrap_data)
        
        if unwrapped:
            msg = NostrMessage(
                sender=unwrapped.sender_pubkey,
                content=unwrapped.content,
                message_type="dm",
                raw_event=event
            )
            
            for callback in self.callbacks:
                callback(msg)
    
    async def _handle_dm(self, event: Dict):
        """Handle encrypted DM."""
        if not self.privkey_bytes:
            return
        
        sender = event["pubkey"]
        content = event["content"]
        
        try:
            sender_hex = sender
            our_hex = NostrClient.npub_to_hex(self.npub)
            decrypted = nip04_decrypt(our_hex, sender_hex, content)
            
            msg = NostrMessage(
                sender=sender,
                content=decrypted,
                message_type="dm",
                raw_event=event
            )
            
            for callback in self.callbacks:
                callback(msg)
                
        except Exception as e:
            print(f"{BOLD}[Listener]{RESET} DM decrypt error: {e}")
    
    def stop(self):
        """Stop listening."""
        self.running = False


def get_client(signing_mode: SigningMode = SigningMode.BOT_KEYS) -> NostrClient:
    """Get configured NostrClient instance."""
    config = Config.load()
    
    client = NostrClient(signing_mode=signing_mode)
    
    if config.get("agent.nsec"):
        client.load_keys(config.get("agent.nsec"))
    else:
        npub, nsec = client.generate_keys()
        config.set("agent.npub", npub)
        config.set("agent.nsec", nsec)
        config.save()
    
    return client
