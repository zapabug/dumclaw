#!/usr/bin/env python3
"""Test NIP-46 integration via NostrClient."""

import asyncio
from dumclaw.network.nostr_client import NostrClient, SigningMode

async def main():
    print("=== Testing NostrClient NIP-46 Integration ===\n")
    
    # Get fresh bunker URI from user
    print("Paste bunker URI (or press Enter to skip):")
    uri = input().strip()
    
    if not uri:
        print("No URI provided, skipping NIP-46 test")
        return
    
    # Create client in NIP-46 mode
    client = NostrClient(signing_mode=SigningMode.NIP46)
    
    try:
        # Connect to bunker
        npub = await client.connect_bunker(uri)
        print(f"Connected! Bot npub: {npub}\n")
        
        # Test signing a text note
        print("Creating and signing a text note...")
        event = await client.create_text_note("Hello from NostrClient NIP-46 integration test!")
        print(f"✓ Event signed!")
        print(f"  ID: {event.id[:32]}...")
        print(f"  Pubkey: {event.pubkey}")
        
        # Publish to relay
        print("\nPublishing to relay...")
        success = await client.publish(event, "wss://relay.primal.net")
        print(f"Publish result: {success}")
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
