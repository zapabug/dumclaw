"""
Dumclaw v2 - Nostr Key Generation
Generate and manage Nostr keypairs
"""

import hashlib
import secrets
import base64
from dataclasses import dataclass
from typing import Tuple, Optional

# secp256k1 curve parameters
P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
A = 0
B = 7
GX = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
GY = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

def generate_keypair() -> Tuple[str, str]:
    """Generate a new Nostr keypair.
    
    Returns:
        Tuple of (npub, nsec) as bech32 encoded strings
    """
    # Generate random 32 bytes
    private_bytes = secrets.token_bytes(32)
    
    # Ensure valid scalar (less than N)
    while int.from_bytes(private_bytes, 'big') >= N:
        private_bytes = secrets.token_bytes(32)
    
    # Calculate public key
    public_x, public_y = point_multiply(GX, GY, int.from_bytes(private_bytes, 'big'))
    
    # Encode keys
    nsec = encode_private_key(private_bytes)
    npub = encode_public_key(public_x, public_y)
    
    return npub, nsec


def encode_private_key(private_bytes: bytes) -> str:
    """Encode private key as nsec bech32."""
    return "nsec1" + bech32_encode(private_bytes)


def encode_public_key(x: int, y: int) -> str:
    """Encode public key as npub bech32.
    
    The pubkey is the X coordinate with the parity of Y.
    """
    # Create 32-byte X coordinate
    x_bytes = x.to_bytes(32, 'big')
    
    # Add parity bit to first byte (odd = 1, even = 0)
    if y % 2 == 1:
        x_bytes = (x | (1 << 255)).to_bytes(32, 'big')
    else:
        x_bytes = (x & ~(1 << 255)).to_bytes(32, 'big')
    
    return "npub1" + bech32_encode(x_bytes)


def decode_nsec(nsec: str) -> bytes:
    """Decode nsec bech32 to private key bytes."""
    if not nsec.startswith("nsec1"):
        raise ValueError("Invalid nsec format")
    return bech32_decode(nsec[5:])


def decode_npub(npub: str) -> Tuple[int, int]:
    """Decode npub bech32 to public key coordinates.
    
    Returns:
        Tuple of (x, y) coordinates
    """
    if not npub.startswith("npub1"):
        raise ValueError("Invalid npub format")
    
    x_bytes = bech32_decode(npub[5:])
    x = int.from_bytes(x_bytes, 'big')
    
    # Extract parity from first bit
    parity = (x >> 255) & 1
    x = x & ~(1 << 255)
    
    # Calculate Y from X
    y = recover_y(x, parity)
    
    return x, y


def recover_y(x: int, parity: int) -> int:
    """Recover Y coordinate from X and parity."""
    # y^2 = x^3 + 7 (mod P)
    y_squared = (pow(x, 3, P) + B) % P
    y = pow(y_squared, (P + 1) // 4, P)
    
    # Choose the Y with correct parity
    if y % 2 != parity:
        y = P - y
    
    return y


def inv_mod(a: int, m: int) -> int:
    """Compute modular inverse using extended Euclidean algorithm."""
    if a < 0:
        a = a % m
    g, x, _ = extended_gcd(a, m)
    if g != 1:
        raise ValueError('Modular inverse does not exist')
    return x % m

def extended_gcd(a: int, b: int):
    """Extended Euclidean algorithm."""
    if a == 0:
        return b, 0, 1
    gcd, x1, y1 = extended_gcd(b % a, a)
    x = y1 - (b // a) * x1
    y = x1
    return gcd, x, y

def point_multiply(gx: int, gy: int, scalar: int):
    """Multiply a point by a scalar using Montgomery ladder."""
    result_x = 0
    result_y = 0
    temp_x = gx
    temp_y = gy
    
    for i in range(256):
        if (scalar >> i) & 1:
            if result_x == 0 and result_y == 0:
                result_x, result_y = temp_x, temp_y
            else:
                result_x, result_y = point_add(result_x, result_y, temp_x, temp_y)
        
        if temp_x == 0 and temp_y == 0:
            pass
        else:
            temp_x, temp_y = point_double(temp_x, temp_y)
    
    return result_x, result_y


def point_double(x: int, y: int) -> Tuple[int, int]:
    """Double a point on secp256k1."""
    if x == 0 and y == 0:
        return 0, 0
    
    s = ((3 * x * x) * inv_mod(2 * y, P)) % P
    new_x = (s * s - 2 * x) % P
    new_y = (s * (x - new_x) - y) % P
    
    return new_x, new_y


def point_add(x1: int, y1: int, x2: int, y2: int) -> Tuple[int, int]:
    """Add two points on secp256k1."""
    if x1 == 0 and y1 == 0:
        return x2, y2
    if x2 == 0 and y2 == 0:
        return x1, y1
    
    if x1 == x2:
        if y1 == y2:
            return point_double(x1, y1)
        else:
            return 0, 0
    
    dx = (x2 - x1) % P
    dy = (y2 - y1) % P
    s = (dy * inv_mod(dx, P)) % P
    
    new_x = (s * s - x1 - x2) % P
    new_y = (s * (x1 - new_x) - y1) % P
    
    return new_x, new_y


CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"

def bech32_encode(data: bytes) -> str:
    """Encode data as bech32."""
    values = []
    for byte in data:
        values.append(byte & 0xFF)
    
    # Convert to 5-bit values
    buffer = 0
    bits = 0
    output = []
    
    for value in values:
        buffer = (buffer << 8) | value
        bits += 8
        while bits >= 5:
            bits -= 5
            output.append((buffer >> bits) & 0x1F)
    
    if bits > 0:
        output.append((buffer << (5 - bits)) & 0x1F)
    
    # Convert to characters
    result = []
    for v in output:
        result.append(CHARSET[v])
    
    return ''.join(result)


def bech32_decode(data: str) -> bytes:
    """Decode bech32 to data bytes."""
    data = data.lower()
    
    values = []
    for char in data:
        pos = CHARSET.find(char)
        if pos == -1:
            raise ValueError(f"Invalid character: {char}")
        values.append(pos)
    
    # Convert from 5-bit values
    buffer = 0
    bits = 0
    output = []
    
    for value in values:
        buffer = (buffer << 5) | value
        bits += 5
        while bits >= 8:
            bits -= 8
            output.append((buffer >> bits) & 0xFF)
    
    return bytes(output)


@dataclass
class NostrKeypair:
    """Container for a Nostr keypair."""
    npub: str
    nsec: str
    pubkey_hex: str
    privkey_hex: str
    
    @classmethod
    def generate(cls) -> "NostrKeypair":
        """Generate a new keypair."""
        npub, nsec = generate_keypair()
        privkey_bytes = decode_nsec(nsec)
        pubkey_x, pubkey_y = decode_npub(npub)
        
        return cls(
            npub=npub,
            nsec=nsec,
            pubkey_hex=pubkey_x.to_bytes(32, 'big').hex(),
            privkey_hex=privkey_bytes.hex()
        )
    
    @classmethod
    def from_nsec(cls, nsec: str) -> "NostrKeypair":
        """Create keypair from nsec."""
        privkey_bytes = decode_nsec(nsec)
        privkey_hex = privkey_bytes.hex()
        
        # Calculate public key
        public_x, public_y = point_multiply(GX, GY, int.from_bytes(privkey_bytes, 'big'))
        pubkey_hex = public_x.to_bytes(32, 'big').hex()
        
        # Encode public key
        npub = encode_public_key(public_x, public_y)
        
        return cls(
            npub=npub,
            nsec=nsec,
            pubkey_hex=pubkey_hex,
            privkey_hex=privkey_hex
        )
    
    def mask_nsec(self) -> str:
        """Return masked nsec for display."""
        return f"{self.nsec[:12]}...{self.nsec[-4:]}"
    
    def mask_npub(self) -> str:
        """Return masked npub for display."""
        return f"{self.npub[:12]}...{self.npub[-4:]}"


if __name__ == "__main__":
    print("Generating new Nostr keypair...\n")
    
    keypair = NostrKeypair.generate()
    
    print(f"Public Key (npub): {keypair.npub}")
    print(f"Private Key (nsec): {keypair.nsec}")
    print(f"Pubkey (hex): {keypair.pubkey_hex}")
    print(f"\nMasked display:")
    print(f"  npub: {keypair.mask_npub()}")
    print(f"  nsec: {keypair.mask_nsec()}")
