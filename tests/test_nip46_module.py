#!/usr/bin/env python3
"""
Test NIP-46 Remote Signer
"""

import asyncio
import sys
sys.path.insert(0, '/home/lfg/Git/dumclaw/src')

from dumclaw.network.nip46 import Nip46Signer

BUNKER = "0945ec668afaa9ef39fec9856435a40c473c9b4f3ae5c80a51a1e934457a101c"

async def main():
    print("="*60)
    print("NIP-46 Remote Signer Test")
    print("="*60)
    
    # Create signer
    signer = Nip46Signer()
    signer._remote_pubkey = BUNKER
    
    # Generate URI
    uri = signer.generate_connection_uri("Dumclaw")
    print("\n=== COPY AND PASTE INTO AMBER ===")
    print(uri)
    print("="*60)
    print()
    
    # Wait for connection
    print("Waiting for approval in Amber...")
    try:
        user_pubkey = await signer.wait_for_connection(timeout=60)
        print(f"\n*** CONNECTED! User: {user_pubkey} ***")
        
        # Save state
        signer.save("/tmp/nip46_test.json")
        print("Saved to /tmp/nip46_test.json")
        
        # Test signing
        print("\nSigning text note...")
        print(">>> APPROVE IN AMBER <<<")
        
        signed = await signer.sign_text_note("Hello from Dumclaw NIP-46!")
        print(f"Signed! id: {signed['id'][:16]}...")
        
        print("\n" + "="*60)
        print("SUCCESS!")
        print("="*60)
        
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
