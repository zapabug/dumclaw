#!/usr/bin/env python3
"""
Test: Gerald says Hello World via Bot Keys

Flow:
1. Generate bot keys
2. Create text note "Hello world! - Gerald"
3. Sign with bot keys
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

ADMIN_NPUB = "npub1mqa4auvfmalgs338999h22tf23upfs70uwyetneq0szquqamu7jqkhlfa7"


async def test_gerald_hello():
    print("\n" + "=" * 60)
    print("GERALD SAYS HELLO WORLD (BOT KEYS TEST)")
    print("=" * 60)
    print()
    
    # 1. Configure bot keys
    config = Config.load()
    config.set("signing.mode", "bot_keys")
    config.save()
    print("[1] Configured for bot keys signing")
    print()
    
    # 2. Create NostrClient
    print("[2] Creating NostrClient with bot keys...")
    client = NostrClient(signing_mode=SigningMode.BOT_KEYS)
    
    npub, nsec = client.generate_keys()
    print(f"    Generated npub: {npub}")
    print(f"    Generated nsec: {nsec[:20]}...{nsec[-4:]}")
    print()
    
    # Save keys to config
    config.set("agent.npub", npub)
    config.set("agent.nsec", nsec)
    config.save()
    print("    ✓ Keys saved to config")
    print()
    
    # 3. Gerald says hello
    persona_manager = PersonaManager()
    persona = persona_manager.load_persona(PersonaType.GRUMPY)
    content = f"{persona.greeting} world! - Gerald"
    
    print("[3] Gerald creating 'Hello World' note...")
    print(f"    Content: \"{content}\"")
    
    note_event = await client.create_text_note(content)
    print(f"    ✓ Note created: {note_event.id[:16]}...")
    print()
    
    # 4. Publish note
    print("[4] Publishing note to relays...")
    
    try:
        await client.publish(note_event)
        print("    ✓ Published!")
    except Exception as e:
        print(f"    ✗ Publish failed: {e}")
        return False
    print()
    
    # 5. DM admin confirmation
    print("[5] Sending DM notification to admin...")
    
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
        print()
        print("DM sent to admin:")
        print(f"  {ADMIN_NPUB}")
    else:
        print("✗ TEST FAILED")
    
    return success


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
