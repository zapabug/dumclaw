# Dumclaw v2 - Implementation Plan

> **Status**: IN PROGRESS  
> **Last Updated**: 2026-03-28

---

## Day 1: Network Layer

### `network/keys.py`
- `NostrKeypair` class using `nostr_sdk.Keys`
- `generate()`, `from_nsec()`, `npub`, `nsec` properties

### `network/nip46.py`
- `Nip46Signer` class for bunker support
- `connect_uri()`, `get_public_key()`, `sign_event()`
- `get_encryption_key()`, `set_encryption_key()`
- `save()`, `load()` for connection state

---

## Day 2: Runtime Layer

### `runtime/tier.py`
- `ModelDetector` class
- `detect()` → model name + tier
- `format_detection_result()`

### `runtime/agent.py`
- `DumclawAgent` class
- `__init__(config)`, `chat(message) → str`
- Wires: LLM + memory + Nostr (optional)

---

## Day 3: Memory Layer (3-Layer + Encryption)

### `memory/embedding.py`
- `get_embedder()` → singleton
- `embed(text)`, `embed_batch(texts)`

### `memory/database.py`
- SQLite 3-layer schema:
  1. `interactions` - raw user/agent messages
  2. `embeddings` - vector storage
  3. `wisdom` - extracted facts
- `add_interaction()`, `search()`, `get_memories_for_context()`

### `memory/encrypted_store.py`
- `EncryptedMemoryStore` class
- AES-256-GCM encryption
- Key from bunker or local `.key` file
- `store()`, `retrieve()`, `search_memories()`

---

## Day 4: Wiring

### Fix `wizard.py`
- 3-step flow: Name → Persona → Nostr
- Create agent after config save

### Fix `main.py`
- All imports from correct modules
- `dumclaw start`, `dumclaw web`, `dumclaw memory`

### Update `build.md`
- Source of truth - accurate status

---

## Acceptance Criteria

- [ ] `dumclaw init` → wizard runs → agent created
- [ ] `dumclaw web` → UI loads → chat works
- [ ] `dumclaw memory stats` → shows count
- [ ] Memories encrypted (bunker or local key)
- [ ] `dumclaw signer connect` → bunker flow works

---

## Dependencies

```
nostr-sdk>=0.44.0  # Already in pyproject.toml
ollama>=0.6.0      # Already added
cryptography        # For AES-256-GCM
```
