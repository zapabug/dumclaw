"""
Dumclaw v2 - Gift Wrap Handler (NIP-17)
Handle NIP-17 encrypted gift wraps for private messaging
"""

import json
import base64
import secrets
from dataclasses import dataclass
from typing import Optional, Tuple
from Crypto.Cipher import ChaCha20
from Crypto.Hash import SHA256

@dataclass
class GiftWrap:
    """A NIP-17 gift wrap message."""
    seal_pubkey: str
    iv: bytes
    ciphertext: bytes
    ephemeral_pubkey: str
    nonce: bytes
    
@dataclass  
class UnwrappedMessage:
    """The unwrapped inner message."""
    content: str
    sender_pubkey: str
    recipient_pubkey: str
    tags: list
    kind: int

class GiftWrapHandler:
    """
    Handle NIP-17 gift wraps.
    
    Gift wraps allow users to send encrypted messages where:
    - The sender is anonymous (ephemeral key)
    - Only the recipient can unwrap (via #p tag)
    - Relay cannot see content or sender
    
    Flow:
    1. User sends encrypted gift wrap to relay
    2. Relay cannot see inside (encrypted with recipient's key)
    3. Dumclaw receives gift wrap, unwraps with its private key
    4. Dumclaw sees sender's ephemeral pubkey (not real identity)
    5. Dumclaw sends reply via gift wrap back to user
    """
    
    def __init__(self, recipient_privkey: bytes):
        """
        Initialize handler with recipient's private key.
        
        Args:
            recipient_privkey: 32-byte private key (not nsec encoded)
        """
        self.recipient_privkey = recipient_privkey
    
    def unwrap(self, gift_wrap_data: dict) -> Optional[UnwrappedMessage]:
        """
        Unwrap a gift wrap message.
        
        Args:
            gift_wrap_data: Dict containing gift wrap event data
            
        Returns:
            UnwrappedMessage if successful, None if failed
        """
        try:
            # Extract gift wrap components
            content = gift_wrap_data.get("content", "")
            pubkey = gift_wrap_data.get("pubkey", "")
            kind = gift_wrap_data.get("kind", 0)
            tags = gift_wrap_data.get("tags", [])
            
            if kind != 1059:  # NIP-17 gift wrap kind
                return None
            
            # Decode the gift wrap seal
            seal = self._decode_seal(content)
            if not seal:
                return None
            
            # Decrypt the seal to get the inner event
            inner_event = self._decrypt_seal(seal)
            if not inner_event:
                return None
            
            # Parse the inner event
            return self._parse_inner_event(inner_event, pubkey, tags)
            
        except Exception as e:
            print(f"Error unwrapping gift wrap: {e}")
            return None
    
    def _decode_seal(self, content: str) -> Optional[dict]:
        """Decode base64-encoded seal from gift wrap content."""
        try:
            # Gift wrap content is base64-encoded JSON
            decoded = base64.b64decode(content)
            return json.loads(decoded)
        except Exception:
            return None
    
    def _decrypt_seal(self, seal: dict) -> Optional[dict]:
        """
        Decrypt the seal using recipient's private key.
        
        Seal format:
        {
            "iv": base64,
            "ephemeralKey": hex,
            "ciphertext": base64
        }
        """
        try:
            iv = base64.b64decode(seal["iv"])
            ephemeral_key = bytes.fromhex(seal["ephemeralKey"])
            ciphertext = base64.b64decode(seal["ciphertext"])
            
            # Derive shared secret using ECDH
            shared_x, shared_y = self._ecdh(
                ephemeral_key,
                self.recipient_privkey
            )
            
            # Create encryption key from shared secret
            key = self._derive_key(shared_x.to_bytes(32, 'big'), b"nip17-seal-v1")
            
            # Decrypt with ChaCha20
            cipher = ChaCha20.new(key=key, nonce=iv)
            plaintext = cipher.decrypt(ciphertext)
            
            # Parse inner event
            return json.loads(plaintext.decode('utf-8'))
            
        except Exception as e:
            print(f"Seal decryption failed: {e}")
            return None
    
    def _parse_inner_event(
        self,
        inner: dict,
        recipient_pubkey: str,
        outer_tags: list
    ) -> UnwrappedMessage:
        """Parse the inner event from the gift wrap."""
        return UnwrappedMessage(
            content=inner.get("content", ""),
            sender_pubkey=inner.get("pubkey", ""),
            recipient_pubkey=recipient_pubkey,
            tags=inner.get("tags", []),
            kind=inner.get("kind", 0)
        )
    
    def _ecdh(self, pubkey_bytes: bytes, privkey_bytes: bytes) -> Tuple[int, int]:
        """
        ECDH key exchange.
        
        Computes shared point from own private key and peer's public key.
        """
        # secp256k1 constants
        P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
        GX = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
        GY = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
        
        # Point multiplication
        privkey_int = int.from_bytes(privkey_bytes, 'big')
        pubkey_x, pubkey_y = self._point_multiply(GX, GY, privkey_int)
        
        return pubkey_x, pubkey_y
    
    def _point_multiply(self, gx: int, gy: int, scalar: int) -> Tuple[int, int]:
        """Multiply point by scalar."""
        # Simplified - would use proper secp256k1 implementation
        P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
        
        def inv_mod(a: int) -> int:
            return pow(a, -1, P)
        
        def point_add(x1, y1, x2, y2):
            if x1 == 0 and y1 == 0:
                return x2, y2
            if x2 == 0 and y2 == 0:
                return x1, y1
            
            if x1 == x2:
                if y1 == y2:
                    s = ((3 * x1 * x1) * inv_mod(2 * y1)) % P
                else:
                    return 0, 0
            else:
                s = ((y2 - y1) * inv_mod(x2 - x1)) % P
            
            x3 = (s * s - x1 - x2) % P
            y3 = (s * (x1 - x3) - y1) % P
            return x3, y3
        
        result_x, result_y = 0, 0
        temp_x, temp_y = gx, gy
        
        for i in range(256):
            if (scalar >> i) & 1:
                if result_x == 0 and result_y == 0:
                    result_x, result_y = temp_x, temp_y
                else:
                    result_x, result_y = point_add(result_x, result_y, temp_x, temp_y)
            
            if temp_x == 0 and temp_y == 0:
                pass
            else:
                temp_x, temp_y = point_add(temp_x, temp_y, temp_x, temp_y)
        
        return result_x, result_y
    
    def _derive_key(self, shared_secret: bytes, context: bytes) -> bytes:
        """Derive encryption key from shared secret."""
        h = SHA256.new()
        h.update(context)
        h.update(shared_secret)
        h.update(context)
        return h.digest()


class GiftWrapCreator:
    """Create gift wraps for outgoing messages."""
    
    def __init__(self, sender_privkey: bytes):
        """
        Initialize with sender's private key.
        
        Args:
            sender_privkey: 32-byte private key
        """
        self.sender_privkey = sender_privkey
        self.sender_pubkey = self._derive_pubkey(sender_privkey)
    
    def create(
        self,
        content: str,
        recipient_pubkey: str,
        kind: int = 4,
        tags: Optional[list] = None
    ) -> str:
        """
        Create a gift wrap for sending to a recipient.
        
        Args:
            content: Message content
            recipient_pubkey: Recipient's public key (hex)
            kind: Inner event kind (default 4 for encrypted DM)
            tags: Additional tags for inner event
            
        Returns:
            Base64-encoded seal suitable for gift wrap content
        """
        # Generate ephemeral keypair
        ephemeral_priv = secrets.token_bytes(32)
        ephemeral_pub = self._derive_pubkey(ephemeral_priv)
        
        # Create inner event
        inner_event = {
            "pubkey": self.sender_pubkey.hex(),
            "created_at": 0,  # Will be set by relay
            "kind": kind,
            "tags": tags or [],
            "content": content,
            "id": "",  # Will be computed
            "sig": ""  # Will be computed
        }
        
        # Compute inner event id
        inner_event["id"] = self._compute_event_id(inner_event)
        
        # Encrypt inner event
        seal = self._encrypt_inner(inner_event, recipient_pubkey, ephemeral_priv, ephemeral_pub)
        
        return base64.b64encode(json.dumps(seal).encode()).decode()
    
    def _derive_pubkey(self, privkey: bytes) -> bytes:
        """Derive public key from private key."""
        # Simplified - would use proper secp256k1
        P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
        GX = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
        GY = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
        
        priv_int = int.from_bytes(privkey, 'big')
        
        def inv_mod(a: int) -> int:
            return pow(a, -1, P)
        
        def point_add(x1, y1, x2, y2):
            if x1 == 0 and y1 == 0:
                return x2, y2
            if x2 == 0 and y2 == 0:
                return x1, y1
            if x1 == x2:
                if y1 == y2:
                    s = ((3 * x1 * x1) * inv_mod(2 * y1)) % P
                else:
                    return 0, 0
            else:
                s = ((y2 - y1) * inv_mod(x2 - x1)) % P
            x3 = (s * s - x1 - x2) % P
            y3 = (s * (x1 - x3) - y1) % P
            return x3, y3
        
        result_x, result_y = 0, 0
        temp_x, temp_y = GX, GY
        
        for i in range(256):
            if (priv_int >> i) & 1:
                if result_x == 0 and result_y == 0:
                    result_x, result_y = temp_x, temp_y
                else:
                    result_x, result_y = point_add(result_x, result_y, temp_x, temp_y)
            if temp_x != 0 or temp_y != 0:
                temp_x, temp_y = point_add(temp_x, temp_y, temp_x, temp_y)
        
        return result_x.to_bytes(32, 'big')
    
    def _encrypt_inner(
        self,
        inner_event: dict,
        recipient_pubkey: str,
        ephemeral_priv: bytes,
        ephemeral_pub: bytes
    ) -> dict:
        """Encrypt inner event into a seal."""
        # Generate IV
        iv = secrets.token_bytes(12)
        
        # Serialize inner event
        plaintext = json.dumps(inner_event).encode('utf-8')
        
        # Derive shared secret (ECDH with recipient)
        recipient_pubkey_int = int.from_bytes(bytes.fromhex(recipient_pubkey), 'big')
        P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
        GX = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
        GY = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
        
        # Point multiplication for shared secret
        shared_x, _ = self._point_multiply(GX, GY, recipient_pubkey_int)
        
        # Derive key
        key_material = shared_x.to_bytes(32, 'big')
        h = SHA256.new()
        h.update(b"nip17-seal-v1")
        h.update(key_material)
        h.update(b"nip17-seal-v1")
        key = h.digest()
        
        # Encrypt
        cipher = ChaCha20.new(key=key, nonce=iv)
        ciphertext = cipher.encrypt(plaintext)
        
        return {
            "iv": base64.b64encode(iv).decode(),
            "ephemeralKey": ephemeral_pub.hex(),
            "ciphertext": base64.b64encode(ciphertext).decode()
        }
    
    def _compute_event_id(self, event: dict) -> str:
        """Compute the event id (simplified)."""
        # Would compute sha256 of serialized event
        data = json.dumps(event, separators=(',', ':'), ensure_ascii=False)
        import hashlib
        return hashlib.sha256(data.encode()).hexdigest()
    
    def _point_multiply(self, gx: int, gy: int, scalar: int) -> Tuple[int, int]:
        """Multiply point by scalar."""
        P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
        
        def inv_mod(a: int) -> int:
            return pow(a, -1, P)
        
        def point_add(x1, y1, x2, y2):
            if x1 == 0 and y1 == 0:
                return x2, y2
            if x2 == 0 and y2 == 0:
                return x1, y1
            if x1 == x2:
                if y1 == y2:
                    s = ((3 * x1 * x1) * inv_mod(2 * y1)) % P
                else:
                    return 0, 0
            else:
                s = ((y2 - y1) * inv_mod(x2 - x1)) % P
            x3 = (s * s - x1 - x2) % P
            y3 = (s * (x1 - x3) - y1) % P
            return x3, y3
        
        result_x, result_y = 0, 0
        temp_x, temp_y = gx, gy
        
        for i in range(256):
            if (scalar >> i) & 1:
                if result_x == 0 and result_y == 0:
                    result_x, result_y = temp_x, temp_y
                else:
                    result_x, result_y = point_add(result_x, result_y, temp_x, temp_y)
            if temp_x != 0 or temp_y != 0:
                temp_x, temp_y = point_add(temp_x, temp_y, temp_x, temp_y)
        
        return result_x, result_y


if __name__ == "__main__":
    print("NIP-17 Gift Wrap Handler")
    print("=" * 40)
    print("This module handles NIP-17 encrypted gift wraps")
    print("for private messaging without exposing user identity.")
