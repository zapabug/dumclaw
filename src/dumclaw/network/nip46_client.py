"""
Dumclaw v2 - Nostr Client
NIP-46 Remote Signer Implementation

This module handles NIP-46 remote signing for Dumclaw.
"""

import asyncio
import json
import time
import hashlib
from typing import Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum

try:
    from nostr_sdk import (
        Keys, SecretKey, PublicKey, EventBuilder, Kind, Tag,
        nip44_encrypt, nip44_decrypt, Nip44Version
    )
    NOSTR_SDK_AVAILABLE = True
except ImportError:
    NOSTR_SDK_AVAILABLE = False

from dumclaw.config import Config

BOLD = "\033[1m"
RESET = "\033[0m"

DEFAULT_RELAYS = [
    "wss://relay.primal.net",
    "wss://relay.snort.social",
    "wss://nos.lol",
    "wss://relay.nostr.band",
]


class SigningMode(Enum):
    BOT_KEYS = "bot_keys"
    NIP46 = "nip46"


@dataclass
class SignedEvent:
    id: str
    pubkey: str
    kind: int
    content: str
    tags: list
    created_at: int
    sig: str
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "pubkey": self.pubkey,
            "kind": self.kind,
            "content": self.content,
            "tags": self.tags,
            "created_at": self.created_at,
            "sig": self.sig
        }


class NIP46Error(Exception):
    pass


class NIP46Signer:
    """
    NIP-46 Remote Signer Client.
    
    Implements the client side of NIP-46 for remote event signing.
    """
    
    def __init__(
        self,
        bunker_uri: str,
        permissions: str = "sign_event:1,sign_event:4,get_public_key"
    ):
        if not NOSTR_SDK_AVAILABLE:
            raise NIP46Error("nostr-sdk not installed")
        
        self.bunker_uri = bunker_uri
        self.permissions = permissions
        
        self._parse_uri()
        self._client_keys: Optional[Keys] = None
        self._user_pubkey: Optional[str] = None
        self._connected = False
        
    def _parse_uri(self):
        """Parse bunker:// URI."""
        import re
        
        match = re.match(r"bunker://([a-f0-9]+)\?(.*)", self.bunker_uri)
        if not match:
            raise NIP46Error(f"Invalid bunker URI: {self.bunker_uri}")
        
        self.remote_pubkey = match.group(1)
        query = match.group(2)
        
        self.relays = []
        self.secret = None
        
        for pair in query.split("&"):
            if "=" in pair:
                key, value = pair.split("=", 1)
                if key == "relay":
                    self.relays.append(value)
                elif key == "secret":
                    self.secret = value
        
        if not self.relays:
            raise NIP46Error("No relays in bunker URI")
        if not self.secret:
            raise NIP46Error("No secret in bunker URI")
    
    async def connect(self) -> str:
        """
        Connect to the bunker and get user's public key.
        
        Returns:
            User's public key (hex)
        """
        import websockets
        
        # Generate client keys
        self._client_keys = Keys.generate()
        client_pubkey = self._client_keys.public_key().to_hex()
        client_sk = self._client_keys.secret_key()
        
        print(f"{BOLD}[NIP-46]{RESET} Connecting to bunker...")
        print(f"{BOLD}[NIP-46]{RESET} Remote: {self.remote_pubkey[:16]}...")
        print(f"{BOLD}[NIP-46]{RESET} Client: {client_pubkey[:16]}...")
        
        p_tag = Tag.public_key(PublicKey.parse(self.remote_pubkey))
        
        async def send_request(ws, method, params):
            req_id = f"{method}_{int(time.time()*1000)}"
            request = {"id": req_id, "method": method, "params": params}
            encrypted = nip44_encrypt(
                client_sk, 
                PublicKey.parse(self.remote_pubkey), 
                json.dumps(request), 
                Nip44Version.V2
            )
            builder = EventBuilder(Kind(24133), encrypted).tags([p_tag])
            signed = builder.build(self._client_keys.public_key()).sign_with_keys(self._client_keys)
            await ws.send(json.dumps(["EVENT", json.loads(signed.as_json())]))
            return req_id
        
        # Try each relay
        for relay in self.relays:
            try:
                print(f"{BOLD}[NIP-46]{RESET} Trying {relay}...")
                
                async with websockets.connect(relay) as ws:
                    # Subscribe first
                    await ws.send(json.dumps([
                        "REQ", "nip46",
                        {"kinds": [24133], "#p": [client_pubkey], "since": int(time.time())}
                    ]))
                    await asyncio.sleep(0.3)
                    
                    # Send connect request
                    await send_request(ws, "connect", [
                        self.remote_pubkey,
                        self.secret,
                        self.permissions
                    ])
                    print(f"{BOLD}[NIP-46]{RESET} Please APPROVE in wallet...")
                    
                    # Wait for ack
                    connected = False
                    for _ in range(30):
                        try:
                            msg = await asyncio.wait_for(ws.recv(), timeout=5)
                            data = json.loads(msg)
                            
                            if data[0] == "EVENT":
                                decrypted = nip44_decrypt(
                                    client_sk,
                                    PublicKey.parse(data[2]["pubkey"]),
                                    data[2]["content"]
                                )
                                resp = json.loads(decrypted)
                                
                                if resp.get("result") == "ack":
                                    print(f"{BOLD}[NIP-46]{RESET} ✓ Connected!")
                                    connected = True
                                    break
                                elif resp.get("error"):
                                    print(f"{BOLD}[NIP-46]{RESET} Error: {resp.get('error')}")
                                    break
                                
                        except asyncio.TimeoutError:
                            print(".", end="", flush=True)
                    
                    if connected:
                        self._connected = True
                        self._client_pubkey = client_pubkey
                        self._client_sk = client_sk
                        break
                        
            except Exception as e:
                print(f"{BOLD}[NIP-46]{RESET} {relay}: {e}")
                continue
        
        if not self._connected:
            raise NIP46Error("Failed to connect to bunker")
        
        # Get public key
        print(f"{BOLD}[NIP-46]{RESET} Getting public key...")
        self._user_pubkey = await self._get_public_key()
        print(f"{BOLD}[NIP-46]{RESET} User pubkey: {self._user_pubkey}")
        
        return self._user_pubkey
    
    async def _get_public_key(self) -> str:
        """Get user's public key from bunker."""
        import websockets
        
        client_pubkey = self._client_pubkey
        client_sk = self._client_sk
        
        relay = self.relays[0]
        p_tag = Tag.public_key(PublicKey.parse(self.remote_pubkey))
        
        async def send_request(ws, method, params):
            req_id = f"{method}_{int(time.time()*1000)}"
            request = {"id": req_id, "method": method, "params": params}
            encrypted = nip44_encrypt(client_sk, PublicKey.parse(self.remote_pubkey), json.dumps(request), Nip44Version.V2)
            builder = EventBuilder(Kind(24133), encrypted).tags([p_tag])
            signed = builder.build(self._client_keys.public_key()).sign_with_keys(self._client_keys)
            await ws.send(json.dumps(["EVENT", json.loads(signed.as_json())]))
            return req_id
        
        async with websockets.connect(relay) as ws:
            await ws.send(json.dumps(["REQ", "getpk", {"kinds": [24133], "#p": [client_pubkey], "since": int(time.time())}]))
            await asyncio.sleep(0.3)
            
            req_id = await send_request(ws, "get_public_key", [])
            
            for _ in range(15):
                try:
                    msg = await asyncio.wait_for(ws.recv(), timeout=5)
                    data = json.loads(msg)
                    
                    if data[0] == "EVENT":
                        decrypted = nip44_decrypt(client_sk, PublicKey.parse(data[2]["pubkey"]), data[2]["content"])
                        resp = json.loads(decrypted)
                        
                        if resp.get("id") == req_id:
                            if resp.get("result"):
                                return resp["result"]
                            else:
                                raise NIP46Error(f"get_public_key error: {resp.get('error')}")
                                
                except asyncio.TimeoutError:
                    continue
        
        raise NIP46Error("Timeout getting public key")
    
    async def sign_event(self, event_data: Dict) -> Dict:
        """
        Request event signing from bunker.
        
        Args:
            event_data: Event dict with kind, content, tags, created_at
            
        Returns:
            Signed event dict with id, sig
        """
        import websockets
        
        if not self._connected:
            raise NIP46Error("Not connected to bunker")
        
        client_pubkey = self._client_pubkey
        client_sk = self._client_sk
        p_tag = Tag.public_key(PublicKey.parse(self.remote_pubkey))
        
        async def send_request(ws, method, params):
            req_id = f"{method}_{int(time.time()*1000)}"
            request = {"id": req_id, "method": method, "params": params}
            encrypted = nip44_encrypt(client_sk, PublicKey.parse(self.remote_pubkey), json.dumps(request), Nip44Version.V2)
            builder = EventBuilder(Kind(24133), encrypted).tags([p_tag])
            signed = builder.build(self._client_keys.public_key()).sign_with_keys(self._client_keys)
            await ws.send(json.dumps(["EVENT", json.loads(signed.as_json())]))
            return req_id
        
        relay = self.relays[0]
        
        async with websockets.connect(relay) as ws:
            await ws.send(json.dumps(["REQ", "sign", {"kinds": [24133], "#p": [client_pubkey], "since": int(time.time())}]))
            await asyncio.sleep(0.3)
            
            print(f"{BOLD}[NIP-46]{RESET} Signing request sent...")
            print(f"{BOLD}[NIP-46]{RESET} Please APPROVE in wallet...")
            
            req_id = await send_request(ws, "sign_event", [event_data])
            
            for _ in range(30):
                try:
                    msg = await asyncio.wait_for(ws.recv(), timeout=5)
                    data = json.loads(msg)
                    
                    if data[0] == "EVENT":
                        decrypted = nip44_decrypt(client_sk, PublicKey.parse(data[2]["pubkey"]), data[2]["content"])
                        resp = json.loads(decrypted)
                        
                        if resp.get("id") == req_id:
                            if resp.get("result"):
                                return json.loads(resp["result"])
                            else:
                                raise NIP46Error(f"sign_event error: {resp.get('error')}")
                                
                except asyncio.TimeoutError:
                    print(".", end="", flush=True)
        
        raise NIP46Error("Timeout signing event")
    
    def get_client_secret(self) -> Optional[str]:
        """Get client secret key for reconnection."""
        if self._client_keys:
            return self._client_keys.secret_key().to_hex()
        return None
    
    def is_connected(self) -> bool:
        return self._connected
    
    def get_user_pubkey(self) -> Optional[str]:
        return self._user_pubkey


class NostrClient:
    """
    Nostr client with NIP-46 support.
    """
    
    def __init__(
        self,
        signing_mode: SigningMode = SigningMode.BOT_KEYS
    ):
        if not NOSTR_SDK_AVAILABLE:
            raise NIP46Error("nostr-sdk not installed")
        
        self.signing_mode = signing_mode
        self._keys: Optional[Keys] = None
        self._nip46_signer: Optional[NIP46Signer] = None
        self._config = Config.load()
    
    def generate_keys(self) -> tuple:
        """Generate bot keys."""
        self._keys = Keys.generate()
        sk = self._keys.secret_key()
        return (str(self._keys.public_key()), sk.to_bech32())
    
    def load_keys(self, nsec: str) -> str:
        """Load bot keys from nsec."""
        sk = SecretKey.parse(nsec)
        self._keys = Keys(sk)
        return str(self._keys.public_key())
    
    async def connect_bunker(self, bunker_uri: str) -> str:
        """Connect to NIP-46 bunker."""
        self._nip46_signer = NIP46Signer(bunker_uri)
        return await self._nip46_signer.connect()
    
    async def create_text_note(self, content: str, tags: list = None) -> SignedEvent:
        """Create a text note."""
        if self.signing_mode == SigningMode.BOT_KEYS:
            builder = EventBuilder.text_note(content)
            if tags:
                for tag in tags:
                    builder = builder.tags([tag])
            
            unsigned = builder.build(self._keys.public_key())
            signed = unsigned.sign_with_keys(self._keys)
            
            return self._event_to_signed(signed)
            
        elif self.signing_mode == SigningMode.NIP46:
            if not self._nip46_signer:
                raise NIP46Error("NIP-46 not connected")
            
            # Build unsigned event
            user_pubkey = self._nip46_signer.get_user_pubkey()
            builder = EventBuilder.text_note(content)
            unsigned = builder.build(PublicKey.parse(user_pubkey))
            unsigned_data = json.loads(unsigned.as_json())
            unsigned_data["created_at"] = int(time.time())
            
            # Sign via bunker
            signed_data = await self._nip46_signer.sign_event(unsigned_data)
            
            return SignedEvent(
                id=signed_data["id"],
                pubkey=signed_data["pubkey"],
                kind=signed_data["kind"],
                content=signed_data["content"],
                tags=signed_data["tags"],
                created_at=signed_data["created_at"],
                sig=signed_data["sig"]
            )
        
        raise NIP46Error("Unknown signing mode")
    
    async def create_dm(self, recipient_npub: str, content: str) -> SignedEvent:
        """Create an encrypted DM."""
        if self.signing_mode == SigningMode.BOT_KEYS:
            recipient = PublicKey.parse(recipient_npub)
            encrypted = nip44_encrypt(
                self._keys.secret_key(),
                recipient,
                content,
                Nip44Version.V2
            )
            
            p_tag = Tag.public_key(recipient)
            builder = EventBuilder(Kind(4), encrypted).tags([p_tag])
            unsigned = builder.build(self._keys.public_key())
            signed = unsigned.sign_with_keys(self._keys)
            
            return self._event_to_signed(signed)
            
        elif self.signing_mode == SigningMode.NIP46:
            raise NIP46Error("NIP-46 DM signing not implemented yet")
        
        raise NIP46Error("Unknown signing mode")
    
    def _event_to_signed(self, event) -> SignedEvent:
        """Convert nostr-sdk Event to SignedEvent."""
        data = json.loads(event.as_json())
        return SignedEvent(
            id=data["id"],
            pubkey=data["pubkey"],
            kind=data["kind"],
            content=data["content"],
            tags=data["tags"],
            created_at=data["created_at"],
            sig=data["sig"]
        )
    
    def is_ready(self) -> bool:
        if self.signing_mode == SigningMode.BOT_KEYS:
            return self._keys is not None
        elif self.signing_mode == SigningMode.NIP46:
            return self._nip46_signer and self._nip46_signer.is_connected()
        return False
