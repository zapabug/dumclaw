"""
Dumclaw Setup Flow Module

Handles the QR code setup flow for connecting to a NIP-46 bunker.
"""

import asyncio
import json
import os
import base64
import time
from pathlib import Path
from typing import Optional, Callable
from dataclasses import dataclass

try:
    from nostr_sdk import (
        Keys, SecretKey, PublicKey, EventBuilder, Kind, Tag,
        nip44_encrypt, nip44_decrypt, Nip44Version
    )
    NOSTR_SDK_AVAILABLE = True
except ImportError:
    NOSTR_SDK_AVAILABLE = False


@dataclass
class SetupState:
    """State for the setup flow."""
    secret: str = ""
    client_pubkey: str = ""
    bunker_pubkey: Optional[str] = None
    relays: list = None
    status: str = "pending"  # pending, waiting, connected, error
    error: Optional[str] = None
    
    def __post_init__(self):
        if self.relays is None:
            self.relays = [
                "wss://nip17.com",
                "wss://relay.primal.net",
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
    
    def __init__(self, state_dir: Optional[Path] = None):
        self.state_dir = state_dir or Path.home() / ".dumclaw"
        self.state_file = self.state_dir / "setup_state.json"
        self.keys: Optional[Keys] = None
        self.state: Optional[SetupState] = None
        self._listeners: list = []
        self._connection_task: Optional[asyncio.Task] = None
        
    def generate_qr_data(self, relays: list = None) -> dict:
        """
        Generate data for QR code display.
        
        Args:
            relays: Optional list of relay URLs. Defaults to SetupState defaults.
        
        Returns dict with:
        - uri: The nostrconnect:// URI
        - secret: The secret for the connection
        - client_pubkey: Dumclaw's public key
        """
        if not NOSTR_SDK_AVAILABLE:
            raise RuntimeError("nostr-sdk not installed")
        
        # Generate new keys
        self.keys = Keys.generate()
        client_pk = self.keys.public_key().to_hex()
        
        # Generate secret
        secret_bytes = os.urandom(32)
        secret = base64.b64encode(secret_bytes).decode()
        
        # Create state FIRST with provided relays or defaults
        self.state = SetupState(
            secret=secret,
            client_pubkey=client_pk,
            status="waiting"
        )
        
        # Override relays if provided
        if relays:
            self.state.relays = relays
        
        # Now safe to use self.state.relays
        relay_params = "&".join([f"relay={r}" for r in self.state.relays])
        
        # Build URI
        uri = f"nostrconnect://{client_pk}?{relay_params}&secret={secret}&name=Dumclaw"
        
        self._save_state()
        
        return {
            "uri": uri,
            "secret": secret,
            "client_pubkey": client_pk,
            "relays": self.state.relays,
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
            json.dump({
                "secret": self.state.secret,
                "client_pubkey": self.state.client_pubkey,
                "bunker_pubkey": self.state.bunker_pubkey,
                "relays": self.state.relays,
                "status": self.state.status,
            }, f)
    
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
    
    async def wait_for_connection(self, timeout: int = 120, 
                                  progress_callback: Optional[Callable] = None) -> str:
        """
        Wait for bunker to connect.
        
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
        
        async def try_relay(relay: str) -> Optional[str]:
            try:
                import websockets
                
                sk = self.keys.secret_key()
                
                async with websockets.connect(relay, ping_interval=None) as ws:
                    # Subscribe for responses
                    since_time = int(time.time())
                    await ws.send(json.dumps([
                        "REQ", f"setup_{int(time.time())}",
                        {"kinds": [24133], "#p": [client_pk], "since": since_time}
                    ]))
                    await asyncio.sleep(0.3)
                    
                    # Send connect request (secret proves we're the right recipient)
                    req_id = f"con_{int(time.time()*1000)}"
                    request = {
                        "id": req_id, 
                        "method": "connect", 
                        "params": [
                            self.state.secret,  # Secret for auth
                            "Dumclaw Setup",
                            "get_public_key,sign_event,get_encryption_key,set_encryption_key"
                        ]
                    }
                    
                    encrypted = nip44_encrypt(
                        sk, 
                        PublicKey.parse(client_pk), 
                        json.dumps(request),
                        Nip44Version.V2
                    )
                    
                    # Build event - no p-tag since we don't know bunker's pubkey yet
                    builder = EventBuilder(Kind(24133), encrypted)
                    signed = builder.build(self.keys.public_key()).sign_with_keys(self.keys)
                    event = json.loads(signed.as_json())
                    
                    await ws.send(json.dumps(["EVENT", event]))
                    
                    # Wait for response
                    start = time.time()
                    while time.time() - start < timeout:
                        try:
                            msg = await asyncio.wait_for(ws.recv(), timeout=5)
                            data = json.loads(msg)
                            
                            if data[0] == "EVENT":
                                bunker_pk = data[2]["pubkey"]
                                
                                # Try to decrypt
                                try:
                                    decrypted = nip44_decrypt(sk, PublicKey.parse(bunker_pk), data[2]["content"])
                                    response = json.loads(decrypted)
                                    
                                    if response.get("result") == "ack":
                                        self.state.bunker_pubkey = bunker_pk
                                        self.state.status = "connected"
                                        self._save_state()
                                        return bunker_pk
                                    elif response.get("error"):
                                        if progress_callback:
                                            progress_callback("error", f"Relay {relay} error: {response.get('error')}")
                                        return None
                                except Exception:
                                    pass
                            elif data[0] == "EOSE":
                                pass
                                
                        except asyncio.TimeoutError:
                            continue
                            
            except Exception as e:
                if progress_callback:
                    progress_callback("error", f"Relay {relay} failed: {e}")
            
            return None
        
        # Try all relays in parallel
        if progress_callback:
            progress_callback("waiting", "Waiting for bunker connection...")
        
        tasks = [try_relay(r) for r in self.state.relays]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Return first successful connection
        for result in results:
            if result and isinstance(result, str):
                if progress_callback:
                    progress_callback("connected", f"Connected to bunker!")
                return result
        
        raise TimeoutError("Connection timeout - did you scan with Bunker?")
    
    def is_connected(self) -> bool:
        """Check if we have an active connection."""
        return self.state is not None and self.state.status == "connected"
    
    def get_bunker_pubkey(self) -> Optional[str]:
        """Get the connected bunker pubkey."""
        if self.state:
            return self.state.bunker_pubkey
        return None
    
    def get_client_keys(self) -> Optional[Keys]:
        """Get the client keys (for signing requests to bunker)."""
        return self.keys
    
    def clear(self):
        """Clear setup state and start fresh."""
        if self.state_file.exists():
            self.state_file.unlink()
        self.state = None
        self.keys = None


def generate_qr_image(uri: str) -> bytes:
    """Generate PNG QR code image."""
    import qrcode
    from io import BytesIO
    
    qr = qrcode.QRCode(
        version=3,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=4,
        border=2,
    )
    qr.add_data(uri)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def display_qr_image(uri: str) -> str:
    """Display QR code in terminal. Returns status message."""
    try:
        png_data = generate_qr_image(uri)
        
        import subprocess
        result = subprocess.run(
            ["img2sixel"],
            input=png_data,
            capture_output=True
        )
        if result.returncode == 0:
            return result.stdout.decode()
    except Exception:
        pass
    
    try:
        import subprocess
        result = subprocess.run(
            ["convert", "-", "sixel:-"],
            input=png_data,
            capture_output=True
        )
        if result.returncode == 0:
            return result.stdout.decode()
    except Exception:
        pass
    
    qr_file = Path.home() / ".dumclaw" / "connect_qr.png"
    qr_file.parent.mkdir(parents=True, exist_ok=True)
    with open(qr_file, "wb") as f:
        f.write(png_data)
    return f"QR saved to: {qr_file}\nOpen this file on your phone to scan."


def generate_uri_display(uri: str) -> str:
    """Generate compact URI display without QR (copy-paste focused)."""
    lines = []
    lines.append("\n" + "─" * 60)
    lines.append("  COPY THIS LINK TO BUNKER:")
    lines.append("─" * 60)
    
    chunk_size = 70
    for i in range(0, len(uri), chunk_size):
        lines.append(uri[i:i+chunk_size])
    
    lines.append("─" * 60 + "\n")
    
    return "\n".join(lines)
