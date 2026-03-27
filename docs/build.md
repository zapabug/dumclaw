# Dumclaw Build Reference

> **For agents:** This file documents the current implementation. Keep it accurate.
> Update when changes are made to the codebase.

---

## ⚠️ Philosophy Update

**Old: "LLM is dumb and limited"** - This was GPT-3 era thinking.

**New: "LLM is interface. Memory is intelligence."**

Modern local models (granite4, qwen2.5, llama3.1) have native tool calling.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                         INTERFACES                            │
│                                                             │
│   Web UI (default) ←─────────────────────── CLI (optional)   │
│                                                             │
│   Nostr (identity/decentralization) ←──── Other channels    │
│   (optional)                                via skills     │
└─────────────────────────────────────────────────────────────┘
```

- **Web UI** = Default LLM interface
- **Nostr** = Built-in identity layer (optional, for decentralization)
- **Other channels** = Add via skills or cloud agents

---

## Tool Commands

```bash
# Install
pip install -e ".[dev]"

# Lint
ruff check src/

# Type check
mypy src/dumclaw/

# Tests
pytest tests/

# Run web UI
python -m dumclaw.main web

# Run agent
python -m dumclaw.main start
```

---

## Project Structure

```
src/dumclaw/
├── main.py                 # CLI entry point ✅
│
├── setup/
│   ├── __init__.py        # Setup module
│   └── flow.py            # QR code setup flow ✅ NEW
│
├── config/
│   ├── __init__.py       # TOML config ✅
│   └── defaults.py       # Defaults
│
├── runtime/
│   └── agent.py          # DumclawAgent ✅
│                         # (memory retrieval wired ✅)
│
├── llm/
│   └── ollama.py        # Ollama client ✅
│                        # (native tool calling)
│
├── memory/
│   ├── database.py       # Basic SQLite ✅
│   ├── embedding.py     # Ollama embeddings ✅
│   ├── encrypted_store.py # Encrypted memory (AES-256-GCM) ✅ NEW
│   └── vector_store.py   # Vector search ✅
│
├── tools/
│   └── __init__.py     # LLM tools (memory_search) ✅
│
├── network/
│   ├── keys.py          # Nostr keys ✅
│   ├── nostr_client.py  # Nostr events ✅
│   ├── giftwrap.py      # NIP-17 ✅
│   ├── nip46.py         # NIP-46 signer ✅ (with setup_key_in_bunker)
│   └── listener.py      # Event listener ✅
│
├── tools/
│   └── __init__.py     # LLM tools (memory_search) ✅ NEW
│
├── skills/
│   ├── manifest.py      # Schema (may become tool definitions)
│   ├── router.py        # ⚠️ May not be needed
│   └── *.py            # Other skill files
│
├── ui/
│   └── web.py          # Web UI ✅
│
└── contextvm/           # CVMI (future)
```

---

## Key Classes

### DumclawAgent (`runtime/agent.py`)

Main agent. Current flow:
```
message → _process_message() → LLM → memory → reply
```

**Needs:** Memory retrieval wired in.

### OllamaClient (`llm/ollama.py`) ✅

Native tool calling supported:
```python
result = client.chat_with_tools(
    model='granite4',
    messages=[...],
    tools=get_all_tools()
)
```

### Tools (`tools/__init__.py`) ✅ NEW

LLM-accessible functions:
```python
from dumclaw.tools import get_all_tools, execute_tool

tools = get_all_tools()  # Returns tool definitions
result = execute_tool("memory_search", {"query": "Portland"})
```

### MemoryDB (`memory/database.py`) ✅

SQLite storage with semantic search:
```python
db.get_memories_for_context(query)  # Returns formatted memories
```

---

## Config Schema

```toml
[agent]
name = "Gerald"
npub = null
nsec = null
persona = "grumpy"

[llm]
model = "granite4:1b"      # Recommended for tool calling
ollama_url = "http://localhost:11434"

[memory]
enabled = true
embed_on_idle = true
```

---

## Memory System ✅

### Layers

```
1. Recent Chat     - Last N messages (conversation_history)
2. Embeddings     - Vector similarity search (MemoryDB.search)
3. Facts          - Stored as conversation entries
4. Identity       - Grows over time through interactions
```

### Methods

```python
db.add_user(content)           # Store user message
db.add_assistant(content)      # Store assistant response
db.get_memories_for_context(q) # Retrieve relevant memories
```

---

## Tool Calling Pattern

```python
# Define tools as functions with docstrings
def get_weather(city: str) -> str:
    """Get current weather for a city."""
    ...

def send_dm(recipient: str, message: str) -> str:
    """Send a direct message via Nostr."""
    ...

def memory_search(query: str) -> str:
    """Search your memories for relevant context."""
    ...

# Pass to Ollama
tools = [get_weather, send_dm, memory_search]
response = chat(model='granite4', messages=messages, tools=tools)
```

---

## Web UI

`ui/web.py` - Single file with HTML/CSS/JS.

### Panels
- System Monitor - RAM/CPU graph
- Relay Status
- System Overview
- Tier Slider - DUM/AGENT/PRO
- Conversation

### Setup Flow

Bunker connection via QR code:

```
┌─────────────────────────────────────────────────────────────┐
│                      SETUP FLOW                              │
│                                                              │
│   1. User clicks "Connect Bunker" in web UI               │
│   2. Dumclaw generates QR code with connection URI         │
│   3. User scans with Bunker app                           │
│   4. Bunker connects TO Dumclaw (secret S1 spent)         │
│   5. Bunker sends its pubkey to Dumclaw                   │
│   6. Dumclaw calls setup_key_in_bunker()                  │
│   7. Bunker generates 256-bit encryption key              │
│   8. Memories encrypted with bunker's key                 │
└─────────────────────────────────────────────────────────────┘
```

### Wizard Flow (Simplified - 3 Steps)

```
┌─────────────────────────────────────────────────────────────┐
│                      WIZARD (3 steps)                        │
│                                                              │
│   Step 1: Name your assistant                                │
│            - Skip = "Dumclaw"                               │
│                                                              │
│   Step 2: Persona                                          │
│            - [1] Professional (DEFAULT)                      │
│            - [2] Friendly                                   │
│            - [3] Grumpy (Gerald style)                      │
│                                                              │
│   Step 3: Nostr Setup                                      │
│            - [1] Connect bunker (RECOMMENDED)               │
│              ├── Configure relays (defaults provided)       │
│              └── QR code OR Paste URI                       │
│            - [2] Paste nsec                                 │
│            - [3] Skip (generate keys + Web UI only)         │
│                                                              │
│   Everything else (Model, Privacy) → Set in browser        │
└─────────────────────────────────────────────────────────────┘
```

**Key Points:**
- Professional persona is DEFAULT (Gerald/Grumpy might be too hardcore)
- Nostr is NOT a question - it's three direct choices
- Bunker is most recommended for identity + encryption
- Relays configurable for bunker connection
- Model/Privacy configured in browser UI

**Nostr Setup (Optional - Step 2):**
```
┌─────────────────────────────────────────────────────────────┐
│                  NOSTR (optional, built-in)                   │
│                                                              │
│   User asks: "How should Dumclaw communicate?"              │
│                                                              │
│   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    │
│   │   Web UI    │    │   Bunker    │    │   Keys      │    │
│   │   Only      │    │  (NIP-46)   │    │  (NIP-19)   │    │
│   └─────────────┘    └─────────────┘    └─────────────┘    │
│         │                  │                  │             │
│         ▼                  ▼                  ▼             │
│   Local only,         Bunker provides      Generate keys    │
│   no network          identity + keys       but may not      │
│                       + encryption          be used if       │
│                                              bunker added    │
└─────────────────────────────────────────────────────────────┘
```

**Key Points:**
- Dumclaw ALWAYS generates keys (for UUID/addressing)
- Keys MIGHT NOT be used if bunker is connected
- User can recover keys later via export
- Nostr is optional - Dumclaw works with just Web UI
- Bunker provides identity + encryption for memories

### Setup API Endpoints

```
GET  /api/setup/qr       - Generate QR code data
GET  /api/setup/status   - Check connection status
POST /api/setup/wait     - Wait for bunker connection
POST /api/setup/complete - Initialize encryption key
```

### Setup Module

`setup/flow.py` - SetupFlow class:
```python
from dumclaw.setup import SetupFlow, generate_ascii_qr

setup = SetupFlow()
qr_data = setup.generate_qr_data()  # Returns URI for QR
await setup.wait_for_connection()   # Wait for bunker
```

---

## Portable Identity

```
~/.dumclaw/
├── memories.db        # SQLite
├── embeddings/        # Vectors
├── config.toml       # Settings
└── identity.json     # npub + keys

# Export
tar -czf gerald-backup.tar.gz ~/.dumclaw/

# Import on new machine
tar -xzf gerald-backup.tar.gz -C ~/
```
