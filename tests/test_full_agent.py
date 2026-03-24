#!/usr/bin/env python3
"""
Dumclaw v2 - Full Agent Loop Test Suite
Tests the complete agent pipeline including Nostr DM functionality.
Uses nostr-sdk for proper event signing.
"""

import asyncio
import sys
import json
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from dumclaw.config import Config
from dumclaw.llm.ollama import OllamaClient, GenerationRequest
from dumclaw.runtime.orchestrator import Orchestrator
from dumclaw.memory import VectorStore, get_db
from dumclaw.runtime.privacy import get_shield

RELAY = "wss://relay.snort.social"
TARGET_NPUB = "npub1mqa4auvfmalgs338999h22tf23upfs70uwyetneq0szquqamu7jqkhlfa7"


class TestResult:
    def __init__(self, name: str):
        self.name = name
        self.passed = False
        self.error = None
        self.duration = 0.0


def print_result(result: TestResult):
    status = "PASS" if result.passed else "FAIL"
    duration = f"({result.duration:.2f}s)"
    print(f"  [{status}] {result.name} {duration}")
    if result.error:
        print(f"         {result.error[:160]}")


def run_sync_test(name: str, test_fn) -> TestResult:
    """Run a synchronous test."""
    result = TestResult(name)
    start = time.time()
    try:
        result.passed = bool(test_fn())
        result.error = None
    except Exception as e:
        result.passed = False
        result.error = str(e)
    finally:
        result.duration = time.time() - start
    return result


async def run_async_test(name: str, test_fn) -> TestResult:
    """Run an async test."""
    result = TestResult(name)
    start = time.time()
    try:
        result.passed = bool(await test_fn())
        result.error = None
    except Exception as e:
        result.passed = False
        result.error = str(e)
    finally:
        result.duration = time.time() - start
    return result


async def test_llm_ping(client: OllamaClient, model: str) -> bool:
    """Test 1: LLM basic generation"""
    request = GenerationRequest(
        model=model,
        prompt="Respond with exactly the word 'pong'",
        max_tokens=20,
        temperature=0.1,
    )
    response = client.generate(request)
    return "pong" in response.response.lower()


async def test_llm_math(client: OllamaClient, model: str) -> bool:
    """Test 2: LLM math capability"""
    request = GenerationRequest(
        model=model,
        prompt="What is 2+2? Answer with only the number.",
        max_tokens=10,
        temperature=0.1,
    )
    response = client.generate(request)
    return "4" in response.response


def test_orchestrator_basic() -> bool:
    """Test 3: Orchestrator basic intent parsing"""
    orchestrator = Orchestrator()
    actions = orchestrator.get_available_actions()
    return "respond" in actions


def test_orchestrator_execute() -> bool:
    """Test 4: Orchestrator executes respond action"""
    orchestrator = Orchestrator()
    result = orchestrator.process("Say hello world")
    return len(result) > 0


async def test_nostr_client() -> bool:
    """Test 5: NostrClient with nostr-sdk"""
    try:
        from dumclaw.network.nostr_client import NostrClient, SigningMode
        
        client = NostrClient(signing_mode=SigningMode.BOT_KEYS)
        
        # Generate keys
        npub, nsec = client.generate_keys()
        print(f"\n    Generated npub: {npub[:20]}...")
        
        return len(npub) > 0 and len(nsec) > 0
    except Exception as e:
        print(f"\n    NostrClient error: {e}")
        return False


async def test_nostr_text_note() -> bool:
    """Test 6: Create and send text note via nostr-sdk"""
    try:
        from dumclaw.network.nostr_client import NostrClient, SigningMode
        
        client = NostrClient()
        client.generate_keys()
        
        # Create text note
        event = await client.create_text_note(f"Test from Dumclaw v2 at {int(time.time())}")
        
        print(f"\n    Event ID: {event.id[:16]}...")
        print(f"    Kind: {event.kind}")
        
        # Publish to relay
        success = await client.publish(event, RELAY)
        
        return success
    except Exception as e:
        print(f"\n    Text note error: {e}")
        return False


async def test_nostr_dm() -> bool:
    """Test 7: Create and send DM via nostr-sdk"""
    try:
        from dumclaw.network.nostr_client import NostrClient, SigningMode
        
        client = NostrClient()
        client.generate_keys()
        
        # Create DM
        event = await client.create_dm(TARGET_NPUB, f"Hello from Dumclaw v2! Test at {int(time.time())}")
        
        print(f"\n    DM Event ID: {event.id[:16]}...")
        print(f"    Kind: {event.kind}")
        
        # Publish to relay
        success = await client.publish(event, RELAY)
        
        return success
    except Exception as e:
        print(f"\n    DM error: {e}")
        return False


def test_memory_add() -> bool:
    """Test 8: Store interaction in memory"""
    try:
        db = get_db()
        test_content = f"Test memory at {time.time()}"
        interaction_id = db.add_interaction(
            session_id=str(uuid.uuid4()),
            user_message=test_content,
            agent_response="Test response",
            intent="test",
        )
        return interaction_id is not None and interaction_id > 0
    except Exception as e:
        print(f"\n    Memory add error: {e}")
        return False


def test_memory_search() -> bool:
    """Test 9: Search memory"""
    try:
        store = VectorStore()
        results = store.search("test", top_k=1)
        return True
    except Exception as e:
        print(f"\n    Memory search error: {e}")
        return False


def test_privacy_shield() -> bool:
    """Test 10: Privacy shield output sanitization"""
    shield = get_shield()
    test_text = "My npub is npub1mqa4auvfmalgs338999h22tf23upfs70uwyetneq0szquqamu7jqkhlfa7"
    sanitized = shield.check_output(test_text, source="test")
    return sanitized != test_text


def test_full_loop() -> bool:
    """Test 11: Full agent loop"""
    orchestrator = Orchestrator()
    result = orchestrator.process("What is the capital of France?")
    return len(result) > 0


async def main():
    print("\n" + "=" * 60)
    print("DUMCLAW v2 - FULL AGENT LOOP TEST SUITE")
    print("Using nostr-sdk for proper event signing")
    print("=" * 60)
    
    config = Config.load()
    model = config.get("llm.model", "granite4:1b")
    embedding_model = config.get("llm.embedding_model", "nomic-embed-text")
    signing_mode = config.get("signing.mode", "bot_keys")
    
    print(f"\nConfiguration:")
    print(f"  Model: {model}")
    print(f"  Embedding: {embedding_model}")
    print(f"  Signing: {signing_mode}")
    print(f"  Relay: {RELAY}")
    print(f"  Agent: {config.get('agent.name')}")
    print()
    
    client = OllamaClient()
    results = []
    
    results.append(await run_async_test("1. LLM Ping", lambda: test_llm_ping(client, model)))
    results.append(await run_async_test("2. LLM Math", lambda: test_llm_math(client, model)))
    results.append(run_sync_test("3. Orchestrator Init", test_orchestrator_basic))
    results.append(run_sync_test("4. Orchestrator Execute", test_orchestrator_execute))
    results.append(await run_async_test("5. NostrClient Init", test_nostr_client))
    results.append(await run_async_test("6. Nostr Text Note", test_nostr_text_note))
    results.append(await run_async_test("7. Nostr DM Send", test_nostr_dm))
    results.append(run_sync_test("8. Memory Add", test_memory_add))
    results.append(run_sync_test("9. Memory Search", test_memory_search))
    results.append(run_sync_test("10. Privacy Shield", test_privacy_shield))
    results.append(run_sync_test("11. Full Agent Loop", test_full_loop))
    
    for r in results:
        print_result(r)
    
    passed = sum(1 for r in results if r.passed)
    total = len(results)
    
    print("\n" + "-" * 60)
    print(f"RESULTS: {passed}/{total} tests passed")
    
    if passed == total:
        print("ALL TESTS PASSED")
    else:
        print(f"NICE: {passed}/{total} tests working!")
    
    print("=" * 60 + "\n")
    
    return passed == total


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
