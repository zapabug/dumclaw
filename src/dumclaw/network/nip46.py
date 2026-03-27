"""
Dumclaw NIP-46 Remote Signer Module

Handles NIP-46 remote signing via Amber or any NIP-46 compatible wallet.
"""

import asyncio
import json
import time
from datetime import datetime
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, asdict
from pathlib import Path

try:
    from nostr_sdk import (
        Keys, SecretKey, PublicKey, EventBuilder, Kind, Tag,
        nip44_encrypt, nip44_decrypt, Nip44Version
    )
    NOSTR_SDK_AVAILABLE = True
except ImportError:
    NOSTR_SDK_AVAILABLE = False

DEFAULT_RELAYS = [
    "wss://relay.primal.net",
    "wss://relay.snort.social",
    "wss://nos.lol",
]

DEFAULT_PERMISSIONS = ["get_public_key", "sign_event:1", "sign_event:4"]


@dataclass
class Nip46Connection:
    """Saved NIP-46 connection state."""
    version: int = 1
    client_sk: str = ""
    client_pk: str = ""
    user_pubkey: str = ""
    remote_pubkey: str = ""
    relays: List[str] = None
    permissions: List[str] = None
    connected_at: str = ""
    
    def __post_init__(self):
        if self.relays is None:
            self.relays = DEFAULT_RELAYS.copy()
        if self.permissions is None:
            self.permissions = DEFAULT_PERMISSIONS.copy()
    
    def to_dict(self) -> Dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict) -> "Nip46Connection":
        return cls(**data)


class Nip46Signer:
    """
    NIP-46 Remote Signer Client.
    
    Usage:
        # Setup (first time)
        signer = Nip46Signer()
        uri = signer.generate_connection_uri("Dumclaw")
        # Display URI, user pastes into Amber
        user_pubkey = await signer.wait_for_connection()
        signer.save("state.json")
        
        # Load existing connection
        signer = Nip46Signer.load("state.json")
        if await signer.reconnect():
            signed = await signer.sign_event(event_data)
    """
    
    def __init__(
        self,
        relays: List[str] = None,
        permissions: List[str] = None
    ):
        if not NOSTR_SDK_AVAILABLE:
            raise RuntimeError("nostr-sdk not installed: pip install nostr-sdk")
        
        self.relays = relays or DEFAULT_RELAYS.copy()
        self.permissions = permissions or DEFAULT_PERMISSIONS.copy()
        
        self._keys: Optional[Keys] = None
        self._user_pubkey: Optional[str] = None
        self._connected = False
        self._remote_pubkey: Optional[str] = None
        
    @property
    def client_pubkey(self) -> Optional[str]:
        if self._keys:
            return self._keys.public_key().to_hex()
        return None
    
    @property
    def is_connected(self) -> bool:
        return self._connected
    
    @property
    def user_pubkey(self) -> Optional[str]:
        return self._user_pubkey
    
    def generate_keys(self):
        """Generate new client keypair."""
        self._keys = Keys.generate()
        return self._keys.secret_key().to_hex()
    
    def generate_connection_uri(self, name: str = "Dumclaw") -> str:
        """
        Generate nostrconnect:// URI for QR display.
        
        Returns:
            URI string for user to paste/scan into Amber
        """
        if not self._keys:
            self.generate_keys()
        
        client_pk = self.client_pubkey
        
        # Build relay params
        relay_params = "&".join([f"relay={r}" for r in self.relays])
        
        # Build permissions
        perms = ",".join(self.permissions)
        
        uri = f"nostrconnect://{client_pk}?{relay_params}&secret=connect&name={name}&perms={perms}"
        return uri
    
    def generate_qr(self, uri: str = None) -> str:
        """
        Generate ASCII QR code for terminal display.
        
        Args:
            uri: URI to encode, or generates new connection URI if None
            
        Returns:
            Path to QR code PNG file
        """
        import qrcode
        import tempfile
        
        if uri is None:
            uri = self.generate_connection_uri()
        
        # Generate QR code
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(uri)
        qr.make(fit=True)
        
        # Create image
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Save to temp file
        temp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        img.save(temp.name)
        
        return temp.name
    
    def print_qr(self, uri: str = None):
        """
        Print ASCII QR code to terminal.
        
        Args:
            uri: URI to encode, or generates new connection URI if None
        """
        try:
            import qrcode
        except ImportError:
            print("Install qrcode: pip install qrcode[pil]")
            return
        
        if uri is None:
            uri = self.generate_connection_uri()
        
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=4,
            border=2,
        )
        qr.add_data(uri)
        qr.make(fit=True)
        
        # Print ASCII
        print("\n" + "=" * 50)
        print("  SCAN THIS QR CODE WITH AMBER")
        print("=" * 50 + "\n")
        
        for row in qr.modules:
            line = ""
            for cell in row:
                line += "██" if cell else "  "
            print(line)
        
        print("\n" + "-" * 50)
        print("  OR COPY THIS URI:")
        print("-" * 50)
        print(uri)
        print("-" * 50 + "\n")
    
    async def connect_uri(self, uri: str) -> str:
        """
        Connect using a bunker:// or nostrconnect:// URI.
        
        Args:
            uri: The URI pasted from Amber
            
        Returns:
            User's public key
        """
        if uri.startswith("bunker://"):
            return await self._connect_bunker(uri)
        elif uri.startswith("nostrconnect://"):
            return await self._connect_nostrconnect(uri)
        else:
            raise ValueError(f"Invalid URI scheme. Expected bunker:// or nostrconnect://")
    
    async def _connect_bunker(self, uri: str) -> str:
        """Connect using a bunker:// URI."""
        from urllib.parse import urlparse, parse_qs
        
        # Parse bunker URI
        uri_clean = uri.replace("bunker://", "")
        parts = uri_clean.split("?")
        remote = parts[0]
        
        params = {}
        if len(parts) > 1:
            for pair in parts[1].split("&"):
                if "=" in pair:
                    key, value = pair.split("=", 1)
                    if key == "relay":
                        if "relays" not in params:
                            params["relays"] = []
                        params["relays"].append(value)
                    else:
                        params[key] = value
        
        # Generate client keys if not exists
        if not self._keys:
            self.generate_keys()
        
        # Update state
        self.relays = params.get("relays", self.relays)
        self._remote_pubkey = remote
        secret = params.get("secret", "")
        
        # Connect
        await self._connect(secret)
        
        # Get user pubkey
        self._user_pubkey = await self.get_public_key()
        
        return self._user_pubkey
    
    async def _connect_nostrconnect(self, uri: str) -> str:
        """Connect using a nostrconnect:// URI."""
        # Parse URI
        parsed = self._parse_uri(uri)
        
        # Generate client keys if not exists
        if not self._keys:
            self.generate_keys()
        
        # Update relays from URI
        self.relays = parsed["relays"]
        self._remote_pubkey = parsed["remote"]
        
        # Connect
        await self._connect(parsed.get("secret", ""))
        
        # Get user pubkey
        self._user_pubkey = await self.get_public_key()
        
        return self._user_pubkey
    
    def _parse_uri(self, uri: str) -> Dict:
        """Parse nostrconnect:// URI."""
        if not uri.startswith("nostrconnect://"):
            raise ValueError(f"Invalid URI: {uri}")
        
        parts = uri.replace("nostrconnect://", "").split("?")
        remote = parts[0]
        
        params = {}
        if len(parts) > 1:
            for pair in parts[1].split("&"):
                if "=" in pair:
                    key, value = pair.split("=", 1)
                    value = value.replace("%3A", ":").replace("%2F", "/").replace("%2C", ",")
                    if key == "relay":
                        if "relays" not in params:
                            params["relays"] = []
                        params["relays"].append(value)
                    else:
                        params[key] = value
        
        return {
            "remote": remote,
            "relays": params.get("relays", self.relays),
            "secret": params.get("secret", ""),
            "perms": params.get("perms", "").split(",") if params.get("perms") else []
        }
    
    async def _connect(self, secret: str = "") -> bool:
        """Send connect request and wait for ack."""
        client_pk = self.client_pubkey
        
        perms_str = ",".join(self.permissions)
        
        response = await self._send_request(
            "connect",
            [self._remote_pubkey, secret, perms_str]
        )
        
        if response.get("result") == "ack":
            self._connected = True
            return True
        
        if response.get("error"):
            raise RuntimeError(f"Connection failed: {response.get('error')}")
        
        return False
    
    async def wait_for_connection(self, timeout: int = 120) -> str:
        """
        Wait for user to approve connection in Amber.
        
        Call after displaying URI from generate_connection_uri().
        For nostrconnect:// URIs, the bunker pubkey is discovered from the response.
        """
        if not self._keys:
            self.generate_keys()
        
        client_pk = self.client_pubkey
        
        # Start listening on all relays
        listeners = []
        for relay in self.relays:
            try:
                listener = asyncio.create_task(self._listen_for_ack(relay, client_pk, timeout))
                listeners.append(listener)
            except Exception as e:
                print(f"Failed to connect to {relay}: {e}")
        
        if not listeners:
            raise RuntimeError("No relays available")
        
        # Wait for first successful ack
        done, pending = await asyncio.wait(
            listeners,
            return_when=asyncio.FIRST_COMPLETED
        )
        
        for task in pending:
            task.cancel()
        
        for task in done:
            result = task.result()
            if result:
                self._connected = True
                self._user_pubkey = await self.get_public_key()
                return self._user_pubkey
        
        raise TimeoutError("Connection timeout - did you approve in Amber?")
    
    async def _listen_for_ack(self, relay: str, client_pk: str, timeout: int) -> bool:
        """Listen for ack on a single relay. Discovers bunker pubkey from response."""
        import websockets
        
        sk = self._keys.secret_key()
        
        # For nostrconnect://, we don't know the bunker's pubkey yet
        # Subscribe for responses and discover bunker's pubkey from the response
        since_time = int(time.time())
        
        try:
            async with websockets.connect(relay, ping_interval=None) as ws:
                # Subscribe for responses
                await ws.send(json.dumps([
                    "REQ", f"ack_{int(time.time())}",
                    {"kinds": [24133], "#p": [client_pk], "since": since_time}
                ]))
                await asyncio.sleep(0.3)
                
                # Send connect request WITHOUT p-tag (bunker pubkey unknown)
                req_id = f"con_{int(time.time()*1000)}"
                request = {"id": req_id, "method": "connect", "params": [
                    "",  # No remote pubkey for nostrconnect
                    "connect",
                    ",".join(self.permissions)
                ]}
                
                encrypted = nip44_encrypt(sk, PublicKey.parse(client_pk), json.dumps(request), Nip44Version.V2)
                
                # No p-tag - send as kind:24133 without recipient tag
                builder = EventBuilder(Kind(24133), encrypted)
                signed = builder.build(self._keys.public_key()).sign_with_keys(self._keys)
                event = json.loads(signed.as_json())
                
                await ws.send(json.dumps(["EVENT", event]))
                
                # Wait for ack
                start = time.time()
                while time.time() - start < timeout:
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=5)
                        data = json.loads(msg)
                        
                        if data[0] == "EVENT":
                            # Response from bunker - extract pubkey
                            bunker_pk = data[2]["pubkey"]
                            
                            # Store discovered bunker pubkey
                            self._remote_pubkey = bunker_pk
                            
                            # Try to decrypt
                            try:
                                decrypted = nip44_decrypt(sk, PublicKey.parse(bunker_pk), data[2]["content"])
                                response = json.loads(decrypted)
                                
                                if response.get("result") == "ack":
                                    return True
                                elif response.get("error"):
                                    print(f"Relay {relay} error: {response.get('error')}")
                                    return False
                            except Exception:
                                pass
                        elif data[0] == "EOSE":
                            pass
                            
                    except asyncio.TimeoutError:
                        continue
                    except Exception:
                        continue
                            
        except Exception as e:
            print(f"Relay {relay} failed: {e}")
        
        return False
    
    async def reconnect(self) -> bool:
        """
        Attempt to reconnect using saved state.
        
        Returns:
            True if connection is valid
        """
        if not self._keys or not self._remote_pubkey:
            return False
        
        try:
            pubkey = await self.get_public_key()
            return True
        except:
            self._connected = False
            return False
    
    async def get_public_key(self) -> str:
        """Get user's public key from bunker."""
        response = await self._send_request("get_public_key", [])
        
        if response.get("result"):
            self._user_pubkey = response["result"]
            return self._user_pubkey
        
        raise RuntimeError(f"get_public_key failed: {response.get('error')}")
    
    async def sign_event(self, event_data: Dict) -> Dict:
        """
        Request event signing via NIP-46.
        
        Args:
            event_data: Dict with kind, content, tags, created_at
            
        Returns:
            Signed event dict with id and sig
        """
        if not self._connected:
            raise RuntimeError("Not connected - call connect_uri() or reconnect() first")
        
        response = await self._send_request("sign_event", [json.dumps(event_data)])
        
        if response.get("result"):
            return json.loads(response["result"])
        
        raise RuntimeError(f"sign_event failed: {response.get('error')}")
    
    async def sign_text_note(self, content: str) -> Dict:
        """Sign a kind:1 text note."""
        event = {
            "kind": 1,
            "created_at": int(time.time()),
            "tags": [],
            "content": content
        }
        return await self.sign_event(event)
    
    async def sign_dm(self, recipient: str, content: str) -> Dict:
        """Sign a kind:4 encrypted DM."""
        encrypted = nip44_encrypt(
            self._keys.secret_key(),
            PublicKey.parse(recipient),
            content,
            Nip44Version.V2
        )
        
        event = {
            "kind": 4,
            "created_at": int(time.time()),
            "tags": [["p", recipient]],
            "content": encrypted
        }
        
        return await self.sign_event(event)
    
    async def call_method(self, method: str, params: List = None) -> Dict:
        """
        Call a custom NIP-46 method.
        
        Args:
            method: Method name (e.g., "get_encryption_key")
            params: List of parameters for the method
            
        Returns:
            Response dict with "result" or "error"
        """
        if not self._connected:
            raise RuntimeError("Not connected - call connect_uri() or reconnect() first")
        
        params = params or []
        response = await self._send_request(method, params)
        
        if "error" in response:
            raise RuntimeError(f"{method} failed: {response.get('error')}")
        
        return response
    
    async def get_encryption_key(self) -> str:
        """
        Get the memory encryption key from the bunker.
        
        Returns:
            Base64-encoded encryption key (256-bit)
        """
        response = await self.call_method("get_encryption_key", [])
        
        if response.get("result"):
            return response["result"]
        
        raise RuntimeError("No encryption key found in bunker")
    
    async def set_encryption_key(self, key: str = None) -> bool:
        """
        Set or generate the memory encryption key in the bunker.
        
        Args:
            key: Optional key to store (base64-encoded). 
                 If None, generates a new 256-bit key.
            
        Returns:
            True if key was set successfully
        """
        if key is None:
            import os
            key_bytes = os.urandom(32)
            import base64
            key = base64.b64encode(key_bytes).decode()
        
        response = await self.call_method("set_encryption_key", [key])
        
        return response.get("result") == "ok"
    
    async def setup_key_in_bunker(self) -> str:
        """
        Initialize the encryption key in the bunker for the first time.
        
        This generates a new 256-bit key and stores it in the bunker.
        The bunker is responsible for keeping this key secure.
        
        Returns:
            The encryption key (base64-encoded)
        """
        import os
        import base64
        
        key_bytes = os.urandom(32)
        key = base64.b64encode(key_bytes).decode()
        
        response = await self.call_method("setup_key_in_bunker", [key])
        
        if response.get("result") == "ok":
            return key
        
        raise RuntimeError(f"setup_key_in_bunker failed: {response.get('error')}")
    
    async def has_encryption_key(self) -> bool:
        """
        Check if the bunker has an encryption key stored.
        
        Returns:
            True if key exists
        """
        try:
            await self.get_encryption_key()
            return True
        except:
            return False
    
    async def ensure_encryption_key(self) -> str:
        """
        Ensure an encryption key exists in the bunker.
        
        If no key exists, generates and stores a new one.
        
        Returns:
            The encryption key
        """
        try:
            return await self.get_encryption_key()
        except:
            await self.set_encryption_key()
            return await self.get_encryption_key()
    
    async def _send_request(self, method: str, params: List) -> Dict:
        """Send a NIP-46 request to all relays and wait for response."""
        import websockets
        
        sk = self._keys.secret_key()
        p_tag = Tag.public_key(PublicKey.parse(self._remote_pubkey))
        req_id = f"{method}_{int(time.time()*1000)}"
        
        # Build request
        request = {"id": req_id, "method": method, "params": params}
        
        # Create signed event
        encrypted = nip44_encrypt(sk, PublicKey.parse(self._remote_pubkey), json.dumps(request), Nip44Version.V2)
        builder = EventBuilder(Kind(24133), encrypted).tags([p_tag])
        signed = builder.build(self._keys.public_key()).sign_with_keys(self._keys)
        event = json.loads(signed.as_json())
        
        # Send to all relays and listen for response
        async def try_relay(relay: str) -> Optional[Dict]:
            try:
                async with websockets.connect(relay, ping_interval=None) as ws:
                    # Subscribe for response with since filter for fresh events only
                    await ws.send(json.dumps([
                        "REQ", "resp",
                        {"kinds": [24133], "#p": [self.client_pubkey], "since": int(time.time())}
                    ]))
                    await asyncio.sleep(0.3)
                    
                    # Send request
                    await ws.send(json.dumps(["EVENT", event]))
                    
                    # Wait for response
                    start = time.time()
                    while time.time() - start < 30:
                        try:
                            msg = await asyncio.wait_for(ws.recv(), timeout=5)
                            data = json.loads(msg)
                            
                            if data[0] == "EVENT":
                                decrypted = nip44_decrypt(sk, PublicKey.parse(data[2]["pubkey"]), data[2]["content"])
                                response = json.loads(decrypted)
                                
                                if response.get("id") == req_id:
                                    return response
                        except asyncio.TimeoutError:
                            continue
                            
            except Exception as e:
                print(f"Relay {relay} failed: {e}")
            
            return None
        
        # Try all relays in parallel
        tasks = [try_relay(r) for r in self.relays]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Return first successful response
        for result in results:
            if result and isinstance(result, dict) and result.get("id") == req_id:
                return result
        
        # Return error if all failed
        return {"error": "No response from any relay", "id": req_id}
    
    def save(self, path: str):
        """Save connection state to JSON file."""
        if not self._keys:
            raise RuntimeError("No keys to save - not connected")
        
        connection = Nip46Connection(
            client_sk=self._keys.secret_key().to_hex(),
            client_pk=self.client_pubkey,
            user_pubkey=self._user_pubkey or "",
            remote_pubkey=self._remote_pubkey or "",
            relays=self.relays,
            permissions=self.permissions,
            connected_at=datetime.now().isoformat()
        )
        
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump(connection.to_dict(), f, indent=2)
    
    @classmethod
    def load(cls, path: str) -> "Nip46Signer":
        """Load connection state from JSON file."""
        with open(path) as f:
            data = json.load(f)
        
        connection = Nip46Connection.from_dict(data)
        
        signer = cls(relays=connection.relays, permissions=connection.permissions)
        
        # Restore keys
        signer._keys = Keys(SecretKey.parse(connection.client_sk))
        signer._user_pubkey = connection.user_pubkey
        signer._remote_pubkey = connection.remote_pubkey
        signer._connected = True
        
        return signer
