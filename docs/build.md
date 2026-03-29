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
│   └── flow.py            # QR code setup flow ✅
│
├── config/
│   └── __init__.py        # TOML config ✅
│
├── onboarding/
│   └── wizard.py          # Setup wizard ✅ (arrow-key menus, QR)
│
├── runtime/
│   ├── __init__.py
│   ├── tier.py            # ModelDetector ✅
│   └── agent.py           # DumclawAgent ✅
│
├── llm/
│   ├── __init__.py        # Module exports ✅
│   ├── ollama.py          # OllamaClient (lazy import) ✅
│   └── provider.py        # LLM detection + GPU monitoring ✅
│
├── memory/
│   ├── __init__.py
│   ├── database.py        # SQLite 3-layer ✅
│   ├── embedding.py       # Ollama embeddings ✅
│   └── encrypted_store.py # AES-256-GCM ✅
│
├── network/
│   ├── __init__.py
│   ├── keys.py            # NostrKeypair ✅
│   └── nip46.py          # Nip46Signer ✅
│
├── ui/
│   └── web.py            # Web UI (npub toggle, VRAM graph) ✅
│
├── skills/                # (future)
│
└── tools/                # (future - native tool calling)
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

Basic chat and embeddings (lazy import - no errors at startup):
```python
from dumclaw.llm import OllamaClient

client = OllamaClient()
models = client.list_models()

response = client.chat(
    model='granite4:1b',
    messages=[{'role': 'user', 'content': 'Hello'}]
)

embeddings = client.embed('nomic-embed-text', 'Hello')
```

### LLM Provider Detection (`llm/provider.py`) ✅

Auto-detects available LLM providers and GPU:
```python
from dumclaw.llm import (
    detect_available_providers,
    recommend_models,
    get_system_info,
    check_nvidia_smi,
)

providers = detect_available_providers()
# ['ollama', 'lmstudio', ...]

sys = get_system_info()
# SystemInfo(ram_gb=15.4, vram_gb=8.0, cpu_cores=6, os='linux')

recommendations = recommend_models(sys)
# [ModelRecommendation(name='llama3.2:3b', ...), ...]
```

### Memory Store (`memory/encrypted_store.py`) ✅

Encrypted memory with AES-256-GCM:
```python
from dumclaw.memory import EncryptedMemoryStore

store = EncryptedMemoryStore()
await store.store('user', 'I love pizza')
results = await store.search_memories('food preferences')
stats = store.get_stats()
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
provider = "ollama"
model = "granite4:1b"  # Set by wizard based on system specs + available models
model_agent = "deepseek-coder-v2:16b"
model_pro = "deepseek-coder-v2:16b"
embedding_model = "nomic-embed-text"
ollama_url = "http://localhost:11434"
# model_dum is set dynamically by wizard (no default in config)

[cloud]
enabled = false
provider = "routstr"  # Nostr-first decentralized AI
endpoint = "https://api.routstr.io"
api_key = null
show_ollama_cloud = false

[memory]
enabled = true
embed_on_idle = true

[security]
owner_npub = null
allowed_npubs = []

[signing]
mode = "bot_keys"  # or "nip46"
nip46_uri = null

[network]
mode = "nostr_web"
relays = ["wss://nip17.com", "wss://relay.primal.net"]

[privacy]
shield_enabled = true
cloud_escalation = false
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
- Conversation (with LLM chat)
- Settings Modal (Cloud, NIP-46, Security, Privacy, Skills tabs)

### Chat Processing

When running `dumclaw web` directly (no agent):
```python
# Uses direct OllamaClient when self.agent is None
llm_client = OllamaClient()
result = llm_client.chat(model=model, messages=[...])
response = result.message.content  # Note: SDK returns ChatResponse object
```

### Cloud Settings

- **Default Provider:** Routstr (Nostr-first decentralized AI)
- **Endpoints:** Routstr, OpenRouter, Groq, Custom
- **PRO Tier:** Can access cloud models if enabled

### Tier System

| Tier | Local Models | Cloud Models | Custom Endpoint |
|------|-------------|--------------|-----------------|
| DUM | ✅ | ❌ | ❌ |
| AGENT | ✅ | ❌ | ❌ |
| PRO | ✅ | ✅ (if toggled) | ✅ (if enabled) |

Models are saved per tier (`model_dum`, `model_agent`, `model_pro`).

### Setup Flow

Bunker connection via CLI wizard:

```
┌─────────────────────────────────────────────────────────────┐
│                      WIZARD FLOW                              │
│                                                              │
│   1. Name assistant                                       │
│   2. Select persona                                       │
│   3. SETUP                                                │
│      ├─ Paste bunker URI                                   │
│      │   └─ Extracts npub + relays from URI              │
│      └─ Generate QR                                        │
│          └─ Display full URI below QR                       │
│                                                              │
│   After setup: Auto-start web option                       │
└─────────────────────────────────────────────────────────────┘
```

### NIP-46 URI Parsing

```python
from dumclaw.onboarding.wizard import parse_uri

uri = "bunker://abc123?relay=wss://relay.example.com&secret=xyz"
npub, relays = parse_uri(uri)
# npub = "abc123..."
# relays = ["wss://relay.example.com"]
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

---

## Wizard Flow

`onboarding/wizard.py` - Modern CLI setup with InquirerPy:

```
1. Name your assistant
2. Persona (Professional/Friendly/Grumpy)
3. SETUP
   ├─ 1: Bunker
   │   ├─ 1a: Paste URI (extracts npub + relays)
   │   └─ 1b: Generate QR (full URI below)
   ├─ 2: Generate new keypair
   ├─ 3: Paste nsec
   └─ 4: Skip
```

### Features
- Arrow-key menus via InquirerPy (modern, no fallback)
- Auto-extracts npub and relays from bunker URI
- Merges user relays with defaults (more relays = better)
- Full untruncated URI displayed under QR
- Auto-start web option after setup
- `--defaults` flag for non-interactive mode
- Detects available Ollama models and selects best for DUM tier
- If no models available: recommends based on system specs (RAM/VRAM)
- Skip option generates keys silently (no nsec confirmation for normies)

### Key Fixes
- [x] Fixed status alternating bug (`startupCompleteShown` flag)
- [x] Fixed model switching (saves to config without agent init)
- [x] Removed `nsec` from config save (bunker mode)
- [x] URI parsing for bunker connections
- [x] Relay merging from bunker URI
- [x] Model display matches actual model (sets `model_dum` alongside `model`)
- [x] Auto-detect available models and select best for DUM tier
- [x] Skip option generates keys silently (no nsec confirmation)
- [x] Logs tab shows real model info (dynamic, not hardcoded)
- [x] Npub display works without agent (reads config directly)
