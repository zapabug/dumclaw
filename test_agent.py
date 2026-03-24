#!/usr/bin/env python3
"""Test script for Dumclaw agent loop and DM functionality."""

import asyncio
import sys
sys.path.insert(0, 'src')

from dumclaw.config import Config
from dumclaw.network.keys import create_nostr_event, decode_nsec, npub_to_hex
from dumclaw.runtime.agent import DumclawAgent
from dumclaw.llm.ollama import OllamaClient
from dumclaw.runtime.orchestrator import Orchestrator

async def test_dm():
    """Test sending a DM."""
    print("\n=== Testing DM Functionality ===\n")
    
    config = Config.load()
    nsec = config.get("agent.nsec")
    target_npub = "npub1mqa4auvfmalgs338999h22tf23upfs70uwyetneq0szquqamu7jqkhlfa7"
    
    print(f"Our npub: {config.get('agent.npub')}")
    print(f"Target npub: {target_npub}")
    
    # Create DM content
    content = "Hello from Dumclaw v2! This is a test DM."
    
    # Convert target npub to hex for tags
    target_hex = npub_to_hex(target_npub)
    print(f"Target hex: {target_hex}")
    
    # Create DM event (kind 4)
    event = create_nostr_event(
        kind=4,
        content=content,
        tags=[["p", target_hex]],
        privkey=nsec
    )
    
    print(f"\nCreated event:")
    print(f"  Kind: {event['kind']}")
    print(f"  Content: {event['content']}")
    print(f"  ID: {event['id']}")
    print(f"  Sig: {event['sig'][:32]}...")
    
    # Send to relay
    relay_url = config.get("network.relay", "wss://relay.dumstr.net")
    print(f"\nSending to relay: {relay_url}")
    
    try:
        import websockets
        async with websockets.connect(relay_url) as ws:
            # Send EVENT message
            await ws.send(f'["EVENT",{str(event).replace(chr(39), chr(34))}]')
            print("DM sent!")
            
            # Wait for response
            response = await asyncio.wait_for(ws.recv(), timeout=5)
            print(f"Relay response: {response}")
    except Exception as e:
        print(f"Error sending DM: {e}")
        print("(This is expected if relay is not available)")

async def test_llm():
    """Test LLM generation."""
    print("\n=== Testing LLM Generation ===\n")
    
    config = Config.load()
    model = config.get("llm.model", "qwen2:1.5b")
    
    print(f"Model: {model}")
    
    client = OllamaClient(model=model)
    
    response = await client.generate("What is 2+2? Answer in one word.")
    print(f"Response: {response}")

async def test_orchestrator():
    """Test orchestrator."""
    print("\n=== Testing Orchestrator ===\n")
    
    config = Config.load()
    model = config.get("llm.model", "qwen2:1.5b")
    
    orchestrator = Orchestrator(model=model)
    
    # Test intent parsing
    intents = orchestrator.parse_intent("Send a DM to npub1mqa4auvfmalgs338999h22tf23upfs70uwyetneq0szquqamu7jqkhlfa7 saying hello")
    
    print(f"Parsed intents: {len(intents)}")
    for intent in intents:
        print(f"  - {intent['action']}: {intent.get('params', {})}")

async def main():
    print("Dumclaw v2 - Agent Loop Test")
    print("=" * 40)
    
    await test_llm()
    await test_orchestrator()
    await test_dm()
    
    print("\n=== Test Complete ===")

if __name__ == "__main__":
    asyncio.run(main())
