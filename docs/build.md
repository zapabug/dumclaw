# Dumclaw Build Reference

> **For agents:** This file documents the current implementation. Keep it accurate.
> Update when changes are confirmed working.

---

## Philosophy

**"LLM is interface. Memory is intelligence."**

Modern local models (granite4, qwen2.5, llama3.1) have native tool calling.

---

## Confirmed Working

### NIP-46 Bunker Connection ✅
- `connect_to_bunker()` works with QR flow
- Session persistence (client_nsec, bunker_pubkey, relays)
- `get_public_key()` returns actual user pubkey
- `sign_event()` works with Amber approval

### Amber-Approved Admin Actions ✅
- User says "set admin <npub>"
- Dumclaw requests sign_event via bunker
- Amber prompts user for approval
- Admin npub extracted and saved after approval
- **Prevents prompt injection attacks!**

### Ollama Tool Calling ✅
- Pass Python functions directly to chat() (2024-2026 approach)
- `get_tools_functions()` returns callable functions with proper signatures
- Skills execute via asyncio.run() wrapper
- Works with: qwen3:8b, qwen3.5:2b, qwen3.5:9b, granite4:350m-h, granite4:1b-h

### Skills Module ✅
- `set_admin_npub` - Amber-approved admin setting
- `send_dm` - Send encrypted DMs via bunker

---

## Confirmed NOT Working

### NIP-46 / Bunker
- Paste URI flow - untested
- Bunker reconnection (restart Dumclaw) - untested
- QR flow reconnection - untested

### Other Features
- DM reception and decryption - code in place, untested
- Relay manager in web UI - code in place, untested
- Memory search and encryption - code in place, untested
- Custom endpoint integration - code in place, untested
- Settings modal tabs - partial implementation
- System prompts tier switching - partial

---

## Project Structure

```
src/dumclaw/
├── network/
│   ├── nip46_client.py    # NIP-46 bunker client ✅
│   └── relay_manager.py   # WebSocket relay connections
│
├── skills/
│   ├── __init__.py        # Skills registry + get_tools_functions() ✅
│   ├── base.py            # BaseSkill, SkillResult ✅
│   ├── set_admin.py       # Amber-approved admin setting ✅
│   └── dm.py              # DM sending skill
│
├── llm/
│   ├── ollama.py          # OllamaClient with tool support ✅
│   └── custom.py          # CustomLLMClient (OpenAI-compatible) ✅
│
├── ui/
│   └── web.py            # Web UI with tool calling
│
├── config/
│   └── __init__.py       # TOML config
│
└── onboarding/
    └── wizard.py         # QR code setup wizard
```

---

## Key APIs

### connect_to_bunker()
```python
from dumclaw.network.nip46_client import connect_to_bunker

bunker = await connect_to_bunker(
    bunker_pubkey,  # hex
    passphrase,      # secret from URI
    relays,         # list of relay URLs
)
```

### get_tools_functions()
```python
from dumclaw.skills import get_tools_functions, initialize_skills

initialize_skills()
tools = get_tools_functions()  # Returns Python functions

# Pass to Ollama
client.chat(model="qwen3:8b", messages=messages, tools=tools)
```

### execute_skill()
```python
from dumclaw.skills import execute_skill

result = await execute_skill("set_admin_npub", npub="npub1...")
# or
result = await execute_skill("send_dm", recipient="npub1...", message="Hello")
```

---

## Config Keys

```toml
[signing]
mode = "nip46"           # or "bot_keys"
bunker_pubkey = "hex"    # NIP-46 bunker pubkey
bunker_secret = "hex"    # Secret from QR/URI
client_nsec = "hex"      # Generated client key
relays = ["wss://..."]   # Client's relays

[security]
admin_npub = "npub1..."  # Amber-approved admin
allowed_npubs = []       # Additional allowed senders
```

---

## Tool Commands

```bash
# Install
pip install -e ".[dev]"

# Lint
ruff check src/

# Run web UI
python -m dumclaw.main web

# Test bunker connection
python test_bunker_connection.py connection
python test_bunker_connection.py admin
```
