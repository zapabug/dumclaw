#!/usr/bin/env python3
"""
Test NIP-46 Remote Signer Integration
"""

import asyncio
import sys
sys.path.insert(0, '/home/lfg/Git/dumclaw/src')

from dumclaw.network.nip46_client import NostrClient, SigningMode

BUNKER_URI = "bunker://0945ec668afaa9ef39fec9856435a40c473c9b4f3ae5c80a51a1e934457a101c?relay=wss://relay.primal.net/&secret=dfc73f05-c912-41ea-9322-d09504e5d220"

async def main():
    print("="*60)
    print("NIP-46 Remote Signer Test")
    print("="*60)
    
    client = NostrClient(signing_mode=SigningMode.NIP46)
    
    try:
        # Connect to bunker
        print("\n1. Connecting to bunker...")
        user_pubkey = await client.connect_bunker(BUNKER_URI)
        print(f"\n   User pubkey: {user_pubkey}")
        
        # Create a text note
        print("\n2. Creating text note...")
        print("   (Approve in wallet when prompted)")
        
        event = await client.create_text_note("Hello from Dumclaw NIP-46 test! 🎉")
        print(f"\n   ✓ Signed event created!")
        print(f"   id: {event.id}")
        print(f"   sig: {event.sig[:40]}...")
        
        print("\n" + "="*60)
        print("SUCCESS!")
        print("="*60)
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
