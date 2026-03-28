# Dumclaw Planning

> **For agents:** This is the backlog/future ideas. Update as you work.
> Move items to build.md when implemented.

---

## 🔴 Current Reality Check

The old "LLM is dumb" philosophy is outdated. Modern models (granite4, qwen2.5, llama3.1) have native tool calling.

**New philosophy: "LLM is interface. Memory is intelligence."**

| Component | Status | Notes |
|-----------|--------|-------|
| Web UI | ✅ Works | FastAPI + HTML/JS, ambient lighting, tier slider |
| CLI | ✅ Works | main.py wired up with all commands |
| LLM Chat | ✅ Works | Ollama client, models load on-demand |
| LLM Module | ✅ Implemented | `llm/ollama.py` with OllamaClient |
| Memory Storage | ✅ Works | SQLite storage, embeddings |
| Gift Wraps | ✅ Works | NIP-17 implemented |
| Skill Router | ⚠️ Exists | Not wired - may not need it with native tool calling |
| Memory Retrieval | ❌ Missing | This is the priority now |
| Portable Identity | ❌ Missing | ~/.dumclaw/ export/import |

---

## New Priority: Memory-First Architecture

**The killer feature is memory retrieval, not skill routing.**

### What's Missing

- [ ] **Memory retrieval system** - Given a query, retrieve relevant memories
- [ ] **Embedding pipeline** - Automatic embedding of conversations
- [ ] **Memory export/import** - Portable ~/.dumclaw/
- [ ] **Context injection** - Include relevant memories in LLM context

### Memory Layers (from WHY_DUMCLAW.md)

```
Layer 1: Recent Chat (last N messages)
Layer 2: Vector Embeddings (semantic search)
Layer 3: Long-term Facts (structured)
Layer 4: Identity & Values (who is this person)
```

---

## Current Sprint: Memory Retrieval ✅

- [x] `memory_search` tool defined in `src/dumclaw/tools/__init__.py`
- [x] `MemoryDB.get_memories_for_context()` method added
- [x] `OllamaClient.chat_with_tools()` with agent loop
- [x] Wired into agent's `_process_message()`
- [x] `add_conversation_pair()` - stores both messages together
- [x] Text search fallback when embeddings unavailable
- [x] **Encrypted memory store** (`memory/encrypted_store.py`)
- [x] AES-256-GCM encryption for memories at rest
- [x] Search index separate from encrypted data

**Encryption Key Management:**
- [x] NIP-46 extended with custom methods
- [x] `get_encryption_key()` - fetch from bunker
- [x] `set_encryption_key()` - store in bunker
- [x] `setup_key_in_bunker()` - initialize key for first time
- [x] Local fallback if NIP-46 unavailable
- [x] No `.key` file when using bunker

**Web UI Memory Integration (NEW):**
- [x] Memory count in System Overview
- [x] Encryption status indicator (🔒 Bunker / 🔒 Local / ⚠ Unlocked)
- [x] Memory search bar in Conversation panel
- [x] `/api/memory/search` endpoint
- [x] Memory search results display

**Setup Flow (NEW):**
- [x] `setup/flow.py` - SetupFlow class for QR code generation
- [x] QR code display in web UI modal
- [x] `/api/setup/qr` - Generate connection URI
- [x] `/api/setup/qr.png` - QR code as PNG image
- [x] `/api/setup/wait` - Wait for bunker connection
- [x] `/api/setup/complete` - Initialize encryption key
- [x] WebSocket listener for bunker connection
- [x] "Connect Bunker" button in System Overview
- [x] `dumclaw bunker connect` - CLI command with ASCII QR
- [x] Memory count in System Overview
- [x] Encryption status indicator (🔒 Bunker / 🔒 Local / ⚠ Unlocked)
- [x] Memory search bar in Conversation panel
- [x] `/api/memory/search` endpoint
- [x] Memory search results display

**Wizard Flow (UPDATED):**
- [x] Step 1: Name your assistant (default: Dumclaw)
- [x] Step 2: Persona (default: Professional, options: Professional, Friendly, Grumpy)
- [x] Step 3: Nostr setup (bunker OR nsec OR skip)
- [x] Relay configuration for bunker
- [x] QR code bug fixed (self.state initialization order)
- [x] Model/Privacy/Relays: Set in browser UI

**Test:** "remember that time we talked about Portland?" ✅ Works

**Web UI v2.0 (RECENT):**
- [x] Simplified 3-step wizard (Name → Persona → Nostr)
- [x] Fixed status alternating bug (`startupCompleteShown` flag)
- [x] Fixed model switching (just saves to config, no agent init needed)
- [x] Removed `nsec` from config save (bunker mode doesn't use it)
- [x] Updated default relays to 2: `["wss://nip17.com", "wss://relay.primal.net"]`

**Remaining Web UI Issues:**
- [ ] Bunker button on main screen (should only be in settings modal)
- [ ] Profile display not implemented (npub/name/picture)
- [ ] Status should show "ALL SYSTEMS GO" after first LLM response

---

## Skill System Redesign

Old thinking: Route message → execute skill
New thinking: LLM has tools defined → native function calling

- [ ] Define tools as JSON schema (weather, dm, post, memory_search)
- [ ] Pass tools to Ollama chat() call
- [ ] Agent loop until no more tool_calls
- [ ] Skills become function definitions, not separate modules

---

## Portable Identity

- [ ] ~/.dumclaw/ export (tar + gpg encrypt)
- [ ] ~/.dumclaw/ import
- [ ] Test: move Gerald from laptop to server

---

## Ideas / Brainstorm

### Memory Features
- [ ] Memory consolidation (summarize old conversations)
- [ ] Memory tagging (mark important moments)
- [ ] Memory sharing (what do you want family to see?)
- [ ] Memory timeline (visual history)

### Gerald Features
- [ ] "Remember when..." command
- [ ] Memory preview on startup
- [ ] Auto-summarize daily interactions
- [ ] Personality traits extraction

### Elder Use Case
- [ ] Family access to Gerald
- [ ] Memory inheritance (what gets passed on)
- [ ] Voice simulation (optional, creepy but requested)

---

## Nice to Have

- [ ] Blossom server integration (media stays local)
- [ ] Nostr sync for memories (portable via relay)
- [ ] Offline mode with cached models

---

## ✅ Actually Working

### Core
- [x] Web UI (`ui/web.py`) - FastAPI + HTML/CSS/JS
- [x] CLI (`main.py`) - All commands wired
- [x] Config system (`config/__init__.py`) - TOML
- [x] LLM client (`llm/ollama.py`) - Ollama integration + tool calling
- [x] Memory (`memory/database.py`) - SQLite storage + semantic search
- [x] Embeddings (`memory/embedding.py`) - Ollama embeddings
- [x] Gift wraps (`network/giftwrap.py`) - NIP-17
- [x] Tool calling (`tools/__init__.py`) - memory_search tool wired

### Not Wired (may not need)
- [~] Skill router (`skills/router.py`) - Native tool calling may replace this
- [~] Orchestrator (`runtime/orchestrator.py`) - Agent loop handles this
