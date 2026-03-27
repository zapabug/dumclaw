"""
Dumclaw v2 - Gift Wrap Handler (NIP-17)
Handle NIP-17 encrypted gift wraps for private messaging.

Uses nostr-sdk for proper event handling and NIP-44 encryption.
Supports both BOT_KEYS and NIP-46 signing modes.
"""

import json
import time
import secrets
import hashlib
from dataclasses import dataclass
from typing import Optional, Union

try:
    from nostr_sdk import (
        Keys, EventBuilder, SecretKey, PublicKey,
        Kind, nip44_encrypt, nip44_decrypt, Nip44Version,
        generate_shared_key, NostrSigner, Tag
    )
    NOSTR_SDK_AVAILABLE = True
except ImportError:
    NOSTR_SDK_AVAILABLE = False


@dataclass
class UnwrappedMessage:
    """The unwrapped inner message from a gift wrap."""
    content: str
    sender_pubkey: str
    recipient_pubkey: str
    tags: list
    kind: int
    rumor_id: Optional[str] = None


class GiftWrapHandler:
    """
    Handle NIP-17 gift wraps.
    
    Unwraps incoming gift wraps to reveal the message content.
    """
    
    def __init__(self, recipient_privkey_hex: str):
        """
        Initialize handler with recipient's private key.
        
        Args:
            recipient_privkey_hex: Private key as hex string (64 chars)
        """
        if not NOSTR_SDK_AVAILABLE:
            raise ImportError("nostr-sdk required: pip install nostr-sdk")
        
        self.recipient_privkey_hex = recipient_privkey_hex
        self.keys = Keys(SecretKey.parse(recipient_privkey_hex))
        self.recipient_pubkey = self.keys.public_key()
    
    def unwrap(self, gift_wrap_data: dict) -> Optional[UnwrappedMessage]:
        """
        Unwrap a gift wrap message.
        
        Args:
            gift_wrap_data: Dict containing gift wrap event data
            
        Returns:
            UnwrappedMessage if successful, None if failed
        """
        try:
            content = gift_wrap_data.get("content", "")
            ephemeral_pubkey_hex = gift_wrap_data.get("pubkey", "")
            tags = gift_wrap_data.get("tags", [])
            
            recipient_pubkey = None
            for tag in tags:
                if tag and tag[0] == "p":
                    recipient_pubkey = tag[1]
                    break
            
            if not recipient_pubkey:
                return None
            
            if recipient_pubkey.lower() != self.recipient_pubkey.to_hex().lower():
                return None
            
            ephemeral_pk = PublicKey.parse(ephemeral_pubkey_hex)
            
            try:
                decrypted_seal = nip44_decrypt(
                    self.keys.secret_key(),
                    ephemeral_pk,
                    content
                )
            except Exception:
                return None
            
            seal_data = json.loads(decrypted_seal)
            sender_pubkey = seal_data.get("pubkey", "")
            
            sender_pk = PublicKey.parse(sender_pubkey)
            encrypted_rumor = seal_data.get("content", "")
            
            try:
                decrypted_rumor = nip44_decrypt(
                    self.keys.secret_key(),
                    sender_pk,
                    encrypted_rumor
                )
            except Exception:
                return None
            
            rumor_data = json.loads(decrypted_rumor)
            
            return UnwrappedMessage(
                content=rumor_data.get("content", ""),
                sender_pubkey=rumor_data.get("pubkey", sender_pubkey),
                recipient_pubkey=recipient_pubkey,
                tags=rumor_data.get("tags", []),
                kind=rumor_data.get("kind", 14),
                rumor_id=rumor_data.get("id", "")
            )
            
        except Exception as e:
            print(f"Error unwrapping gift wrap: {e}")
            return None


class GiftWrapCreator:
    """
    Create NIP-17 gift wraps for outgoing messages.
    
    Supports both BOT_KEYS and NIP-46 signing modes.
    For NIP-46, the rumor and seal are signed via the remote signer.
    The gift wrap itself uses an ephemeral key (anonymous).
    
    Flow:
    1. Create rumor (kind 14) with message content
    2. Sign rumor with sender's real key (via NIP-46 if available)
    3. Create seal (kind 13) - encrypts rumor
    4. Sign seal with sender's real key (via NIP-46 if available)
    5. Create gift wrap (kind 1059) - uses ephemeral key
    """
    
    def __init__(
        self,
        keys: Keys,
        nip46_signer=None
    ):
        """
        Initialize with sender's keys.
        
        Args:
            keys: nostr-sdk Keys object (for pubkey and encryption)
            nip46_signer: Optional Nip46Signer for remote signing
        """
        if not NOSTR_SDK_AVAILABLE:
            raise ImportError("nostr-sdk required: pip install nostr-sdk")
        
        self.keys = keys
        self.nip46_signer = nip46_signer
    
    def _compute_event_id(self, event_dict: dict) -> str:
        """
        Compute event ID as sha256 of serialized event.
        
        Per NIP-01, the ID is computed from:
        [0, pubkey, created_at, kind, tags, content]
        
        The id and sig fields are NOT included in the hash.
        """
        # Build the serialization array (without id and sig)
        parts = [
            0,  # Always 0
            event_dict["pubkey"],
            event_dict["created_at"],
            event_dict["kind"],
            event_dict["tags"],
            event_dict["content"]
        ]
        serialized = json.dumps(parts, separators=(',', ':'), ensure_ascii=False)
        return hashlib.sha256(serialized.encode()).hexdigest()
    
    async def _sign_event(self, event_dict: dict) -> str:
        """
        Sign an event via NIP-46 if available, otherwise local keys.
        
        Args:
            event_dict: Unsigned event dict
            
        Returns:
            Signature as hex string
        """
        if self.nip46_signer:
            # Route through NIP-46 bunker - user must approve
            print(f"{'[NIP-46]'} Signing request via bunker...")
            print(f"{'[NIP-46]'} → Please APPROVE signing in your wallet")
            
            signed = await self.nip46_signer.sign_event(event_dict)
            return signed["sig"]
        else:
            # Local signing
            event_json = json.dumps(event_dict, separators=(',', ':'), ensure_ascii=False)
            event_id = hashlib.sha256(event_json.encode()).hexdigest()
            event_dict["id"] = event_id
            
            # Sign with keys (expects 32 bytes, returns hex string)
            sig = self.keys.sign_schnorr(bytes.fromhex(event_id))
            return sig
    
    async def create_gift_wrap_async(
        self,
        content: str,
        recipient_pubkey: str,
        reply_to: Optional[str] = None
    ) -> dict:
        """
        Create a NIP-17 gift wrap asynchronously.
        
        Signs rumor and seal via NIP-46 bunker if available.
        
        Args:
            content: Message content
            recipient_pubkey: Recipient's public key (hex)
            reply_to: Optional event ID to reply to
            
        Returns:
            Gift wrap event dict ready for publishing
        """
        recipient = PublicKey.parse(recipient_pubkey)
        sender_pubkey = self.keys.public_key()
        sender_pubkey_hex = sender_pubkey.to_hex()
        
        # =====================
        # Step 1: Create rumor (kind 14)
        # =====================
        tags = [["p", recipient_pubkey]]
        if reply_to:
            tags.append(["e", reply_to])
        
        rumor_created_at = int(time.time())
        
        rumor = {
            "kind": 14,
            "pubkey": sender_pubkey_hex,
            "created_at": rumor_created_at,
            "tags": tags,
            "content": content
        }
        
        # Compute rumor id
        rumor["id"] = self._compute_event_id(rumor)
        
        # Sign rumor via NIP-46 or local
        print(f"{'[GiftWrap]'} Signing rumor (kind 14)...")
        rumor["sig"] = await self._sign_event(rumor)
        
        # =====================
        # Step 2: Create seal (kind 13)
        # =====================
        # Encrypt rumor with conversation key
        conv_key = generate_shared_key(self.keys.secret_key(), recipient)
        encrypted_rumor = nip44_encrypt(
            self.keys.secret_key(),
            recipient,
            json.dumps(rumor),
            Nip44Version.V2
        )
        
        seal_created_at = rumor_created_at
        
        seal = {
            "kind": 13,
            "pubkey": sender_pubkey_hex,
            "created_at": seal_created_at,
            "tags": [],
            "content": encrypted_rumor
        }
        
        # Compute seal id and sign
        seal["id"] = self._compute_event_id(seal)
        print(f"{'[GiftWrap]'} Signing seal (kind 13)...")
        seal["sig"] = await self._sign_event(seal)
        
        # =====================
        # Step 3: Create gift wrap (kind 1059)
        # =====================
        # Generate ephemeral keypair for anonymity
        ephemeral_keys = Keys.generate()
        ephemeral_sk = ephemeral_keys.secret_key()
        ephemeral_pk = ephemeral_keys.public_key()
        
        # Encrypt seal with ephemeral key
        wrap_key = generate_shared_key(ephemeral_sk, recipient)
        encrypted_seal = nip44_encrypt(
            ephemeral_sk,
            recipient,
            json.dumps(seal),
            Nip44Version.V2
        )
        
        gift_wrap_created_at = rumor_created_at
        
        gift_wrap = {
            "kind": 1059,
            "pubkey": ephemeral_pk.to_hex(),
            "created_at": gift_wrap_created_at,
            "tags": [["p", recipient_pubkey]],
            "content": encrypted_seal
        }
        
        # Compute gift wrap id
        gift_wrap["id"] = self._compute_event_id(gift_wrap)
        
        # Sign gift wrap with ephemeral key (anonymous)
        # sign_schnorr expects 32 bytes of id and returns hex string
        gift_wrap["sig"] = ephemeral_keys.sign_schnorr(bytes.fromhex(gift_wrap["id"]))
        
        print(f"{'[GiftWrap]'} Gift wrap created (ephemeral: {ephemeral_pk.to_hex()[:16]}...)")
        
        return gift_wrap
    
    def create_gift_wrap(
        self,
        content: str,
        recipient_pubkey: str,
        reply_to: Optional[str] = None
    ) -> dict:
        """
        Create a NIP-17 gift wrap (sync wrapper).
        """
        import asyncio
        
        async def _create():
            return await self.create_gift_wrap_async(content, recipient_pubkey, reply_to)
        
        return asyncio.get_event_loop().run_until_complete(_create())


async def create_gift_wrap_async(
    sender_privkey: str,
    recipient_pubkey: str,
    content: str,
    reply_to: Optional[str] = None
) -> dict:
    """
    Convenience function to create a gift wrap event dict.
    """
    keys = Keys(SecretKey.parse(sender_privkey))
    creator = GiftWrapCreator(keys)
    return await creator.create_gift_wrap_async(content, recipient_pubkey, reply_to)


def create_gift_wrap(
    sender_privkey: str,
    recipient_pubkey: str,
    content: str,
    reply_to: Optional[str] = None
) -> dict:
    """
    Convenience function to create a gift wrap event dict (sync).
    """
    keys = Keys(SecretKey.parse(sender_privkey))
    creator = GiftWrapCreator(keys)
    return creator.create_gift_wrap(content, recipient_pubkey, reply_to)


if __name__ == "__main__":
    print("NIP-17 Gift Wrap Handler")
    print("=" * 40)
    print("This module handles NIP-17 encrypted gift wraps")
    print("for private messaging using nostr-sdk")
