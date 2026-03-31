# Dumclaw v2 - Implementation Plan

> **Version:** 2.2  
> **Last Updated:** 2026-03-30  
> **Status:** 🚧 NIP-46 & TOOL CALLING IMPLEMENTED

---

## Recent Changes (v2.2)

### NIP-46 / Bunker Connection ✅
- `connect_to_bunker()` now works with QR flow
- Fixed: `PublicKey.parse()` bug in `nip44_decrypt()`
- Fixed: `_send_request()` needed `PublicKey`, not hex string
- Session persistence: `client_nsec`, `bunker_pubkey`, `relays` saved
- `sign_event()` works with Amber approval

### Amber-Approved Admin Actions ✅ GAME CHANGER
- User says "set admin <npub>"
- Dumclaw requests `sign_event` via bunker
- Amber prompts user for approval
- **Prevents prompt injection attacks!**
- Admin npub extracted and saved after approval

### Ollama Tool Calling ✅
- Pass Python functions directly to `chat()` (2024-2026 approach)
- `get_tools_functions()` returns callable functions with proper signatures
- Fixed with `inspect.Signature` for parameter names
- Works with: qwen3:8b, qwen3.5:2b, qwen3.5:9b, granite4:350m-h, granite4:1b-h

### Skills Module ✅
- `send_dm` - Send encrypted DMs via bunker (anyone)
- `reply_dm` - Reply to DM (anyone)
- `post_note` - Post public note (anyone)
- `set_admin_npub` - Amber-approved admin setting (anyone)
- `memory_search` - Search memories (admin only)
- `memory_store` - Store memory (admin only)
- `add_allowed_npub` - Add allowed npub (admin only)
- `remove_allowed_npub` - Remove allowed npub (admin only)
- `list_allowed_npubs` - List allowed npubs (admin only)

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                         INTERFACES                            │
│                                                             │
│   Web UI (default) ←─────────────────────── CLI (optional)   │
│                                                             │
│   Nostr (identity/decentralization) ←──── Other channels     │
│   (optional)                                via skills       │
└─────────────────────────────────────────────────────────────┘
```

- **Web UI** = Default LLM interface
- **Nostr** = Built-in identity layer (NIP-46 bunker)
- **Skills** = Tools for LLM (tool calling)

---

## Project Structure

```
src/dumclaw/
├── main.py                 # CLI entry point

├── config/
│   └── __init__.py        # TOML config

├── llm/
│   ├── ollama.py          # OllamaClient with tool support
│   ├── custom.py          # CustomLLMClient (OpenAI-compatible)
│   └── provider.py        # LLM detection + GPU monitoring

├── memory/
│   ├── database.py        # SQLite 3-layer
│   ├── embedding.py       # Ollama embeddings
│   └── encrypted_store.py # AES-256-GCM

├── network/
│   ├── nip46_client.py    # NIP-46 bunker client
│   └── relay_manager.py   # WebSocket relay connections

├── skills/
│   ├── __init__.py       # Registry + get_tools_functions()
│   ├── base.py           # BaseSkill, SkillResult
│   ├── set_admin.py      # Amber-approved admin setting
│   └── dm.py             # DM sending skill

├── ui/
│   └── web.py            # Web UI with tool calling

└── onboarding/
    └── wizard.py          # QR code setup wizard
```

---

## NIP-46 Implementation

### Key Files
- `network/nip46_client.py` - NIP-46 bunker client
- `skills/set_admin.py` - Amber-approved admin setting

### Connection Flow
```python
# 1. QR setup saves: client_nsec, bunker_pubkey, relays
# 2. Reconnection uses saved keys + relays
# 3. connect() sends secret for session establishment
# 4. get_public_key() returns actual user pubkey
# 5. sign_event() forwards to Amber for approval
```

### Critical Fixes
- [x] `nip44_decrypt()` needs `PublicKey`, not hex string
- [x] `connect()` must not use `async with` (closes ws prematurely)
- [x] Relay order matters - primal.net works first

---

## Tool Calling Pattern

```python
from dumclaw.skills import get_tools_functions, initialize_skills

initialize_skills()
tools = get_tools_functions()  # Returns Python functions with signatures

# Pass to Ollama
client.chat(model="qwen3:8b", messages=messages, tools=tools)

# Ollama returns tool_calls, execute with:
result = await execute_skill("set_admin_npub", npub="npub1...")
```

---

## Config Keys

```toml
[signing]
mode = "nip46"           # or "bot_keys"
bunker_pubkey = "hex"    # NIP-46 bunker pubkey
bunker_secret = "hex"     # Secret from QR/URI
client_nsec = "hex"       # Generated client key
relays = ["wss://..."]   # Client's relays

[security]
admin_npub = "npub1..."  # Amber-approved admin
allowed_npubs = []        # Additional allowed senders
```

---

## Testing Status

### ✅ Working
- NIP-46 bunker connection (QR flow)
- Amber-Approved Admin Actions
- Ollama tool calling (qwen3, qwen3.5, granite4)
- Session persistence

### 🚧 Not Tested
- Paste URI flow
- Bunker reconnection (restart Dumclaw)
- DM sending/receiving
- Relay manager in web UI

---

## CLI Commands

```bash
# Web UI
python -m dumclaw.main web

# Status
python -m dumclaw.main status
python -m dumclaw.main config show

# NIP-46 testing
python test_bunker_connection.py connection  # test bunker
python test_bunker_connection.py admin       # test Amber signing
```

---

## Philosophy

**"LLM is interface. Memory is intelligence."**

Modern local models (granite4, qwen2.5, llama3.1) have native tool calling. The priority is memory retrieval and persistence.

---

## Privacy Model

| Data | Shared? |
|------|---------|
| User's Nostr npub | NEVER |
| User's contacts | NEVER |
| User's memories | NEVER |
| Dumclaw's npub | Yes (public identity) |

---

## Documentation

| File | Purpose |
|------|---------|
| `docs/ongoing.md` | Current implementation status |
| `docs/build.md` | Confirmed working features |
| `docs/planning.md` | Backlog, future ideas |
| `docs/ollama.md` | Ollama integration reference |
| `docs/Bunker.md` | NIP-46 bunker reference |
