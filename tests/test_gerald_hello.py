#!/usr/bin/env python3
"""
Test: Gerald says Hello World via NIP-46 Remote Signer

Flow:
1. Connect to NIP-46 bunker (user's wallet)
2. Create text note "Hello world! - Gerald"
3. Sign via NIP-46 (user approves in wallet)
4. Publish to relays
5. DM admin confirmation
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from dumclaw.config import Config
from dumclaw.network.nostr_client import NostrClient, SigningMode
from dumclaw.runtime.persona import PersonaManager, PersonaType

BUNKER_URI = (
    "bunker://0945ec668afaa9ef39fec9856435a40c473c9b4f3ae5c80a51a1e934457a101c"
    "?relay=wss://relay.primal.net/&relay=wss://theforest.nostr1.com/"
    "&relay=wss://nostr.oxtr.dev/&secret=6e0aeca9-1137-4cd9-811a-4125a12cdcc3"
)

ADMIN_NPUB = "npub1mqa4auvfmalgs338999h22tf23upfs70uwyetneq0szquqamu7jqkhlfa7"


async def test_gerald_hello():
    print("\n" + "=" * 60)
    print("GERALD SAYS HELLO WORLD (NIP-46 TEST)")
    print("=" * 60)
    print()
    print("Instructions:")
    print("  1. Approve CONNECTION in your wallet when prompted")
    print("  2. Approve SIGNING for the text note")
    print("  3. Approve SIGNING for the DM notification")
    print()
    
    # 1. Configure NIP-46
    config = Config.load()
    config.set("signing.mode", "nip46")
    config.set("signing.nip46_uri", BUNKER_URI)
    config.save()
    print("[1] NIP-46 configured")
    print(f"    Mode: {config.get('signing.mode')}")
    print()
    
    # 2. Connect to bunker
    print("[2] Connecting to NIP-46 bunker...")
    print("    → Check your wallet to APPROVE connection")
    print()
    
    client = NostrClient(signing_mode=SigningMode.NIP46)
    
    try:
        await client.connect_bunker(BUNKER_URI)
    except Exception as e:
        print(f"    ✗ Connection failed: {e}")
        return False
    
    bot_npub = client.get_npub()
    print(f"    Bot npub: {bot_npub}")
    print()
    
    # 3. Gerald says hello
    persona_manager = PersonaManager()
    persona = persona_manager.get_persona(PersonaType.GRUMPY)
    content = f"{persona['greeting']} world! - Gerald"
    
    print("[3] Gerald creating 'Hello World' note...")
    print(f"    Content: \"{content}\"")
    print("    → Check your wallet to APPROVE signing")
    print()
    
    try:
        note_event = await client.create_text_note(content)
        print(f"    ✓ Note signed: {note_event.id[:16]}...")
    except Exception as e:
        print(f"    ✗ Signing failed: {e}")
        return False
    
    # 4. Publish note
    print()
    print("[4] Publishing note to relays...")
    
    try:
        await client.publish(note_event)
        print("    ✓ Published!")
    except Exception as e:
        print(f"    ✗ Publish failed: {e}")
        return False
    
    # 5. DM admin confirmation
    print()
    print("[5] Sending DM notification to admin...")
    print("    → Check your wallet to APPROVE signing")
    print()
    
    dm_content = "dm sent (gerald helloworld...)"
    
    try:
        dm_event = await client.create_dm(ADMIN_NPUB, dm_content)
        await client.publish(dm_event)
        print("    ✓ DM sent!")
    except Exception as e:
        print(f"    ✗ DM failed: {e}")
        return False
    
    print()
    print("=" * 60)
    print("RESULT: dm sent (gerald helloworld...)")
    print("=" * 60)
    print()
    
    return True


async def main():
    success = await test_gerald_hello()
    
    print()
    if success:
        print("✓ TEST PASSED")
        print()
        print("Check relays to verify:")
        print("  - https://nostr.band")
        print("  - https://snort.social")
    else:
        print("✗ TEST FAILED")
    
    return success


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
