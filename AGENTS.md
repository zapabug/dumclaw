# Dumclaw Agent Reference

> **For agents operating in this repository**
> This file provides build commands, code style, and conventions for agentic coding.

---

## About This Project

**Location**: Original computer (not off-grid server)
**Goal**: Old computer doing smart things via Nostr - private, sovereign AI infrastructure

### Documentation Structure
- `docs/planning.md` - Backlog/brainstorm ideas
- `docs/ongoing.md` - Implemented but NOT TESTED BY USER
- `docs/build.md` - Source of truth, implemented AND tested

### Branch Context
- **This branch (gerald)**: DUM tier - Gerald on old hardware
- **Other branches**: v2 development (agents, build, planning)
- **Do NOT mix**: Keep branch contexts separate

---

## Quick Commands

```bash
# Setup
cd /home/tugajoe/develop/dumclaw
source venv/bin/activate
pip install -e ".[dev]"

# Lint (all files)
ruff check .

# Lint specific file
ruff check listener.py

# Type check
mypy src/dumclaw/

# Run single test
pytest tests/test_name.py::test_function -v

# Run all tests
pytest

# Run Dumclaw (Gerald + strfry relay)
bash start_dumclaw.sh

# Run GMSTR manually
python -u skills/gmstr/gmstr.py gm    # good morning
python -u skills/gmstr/gmstr.py gn    # good night
```

---

## Project Structure

```
/home/tugajoe/develop/dumclaw/
├── listener.py          # WebSocket client - receives DMs via strfry
├── publisher.py         # Async note/DM sending
├── llm.py               # Gerald brain - 2-prompt pattern
├── strfry_monitor.py   # Auto-restart strfry and listener
├── config.py            # Keys and config
├── nip44.py             # NIP-44 decryption
├── start_dumclaw.sh     # Orchestrator
│
├── src/dumclaw/         # V2 modular system
│   ├── llm/             # LLM module
│   ├── memory/          # Memory system
│   ├── network/         # Nostr keys, NIP-46
│   ├── runtime/         # Agent, tier detection
│   └── ui/             # Web UI
│
├── tools/skills/        # Modular skills
├── skills/gmstr/        # GMSTR skill (cron-based)
├── docs/                # Documentation
└── venv/                # Python virtual environment
```

---

## Code Style

### Ruff Configuration (pyproject.toml)
```toml
[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "W", "I", "N", "UP", "B", "C4"]
ignore = ["E501"]
```

### MyPy Configuration
```toml
[tool.mypy]
python_version = "3.11"
strict = true
```

### Conventions

| Rule | Standard |
|------|----------|
| **Indentation** | 4 spaces (not tabs) |
| **Quotes** | Single quotes `'` (prefer) |
| **Strings** | f-strings preferred |
| **Type hints** | Required (strict mode) |
| **Line length** | Max 100 characters |
| **Imports** | stdlib → third-party → local |

### Import Order
```python
# stdlib
import json
import os
import time

# third-party
import requests
import websockets
from pynostr import ...

# local
from config import PRIVATE_KEY
from llm import ask_llm
```

### Function Annotations
```python
def process_command(sender_pubkey: str, plaintext: str, file_data: dict | None = None) -> None:
    """Handle command with file data support."""
    ...
```

### Error Handling
- Use descriptive error messages
- Log errors with context
- Never expose secrets in errors

### Naming
- **Functions**: snake_case `get_db()`, `extract_base64_file()`
- **Classes**: PascalCase `NostrKeypair`, `DumclawAgent`
- **Constants**: UPPER_SNAKE `RELAY`, `PRUNE_INTERVAL`
- **Private**: prefix underscore `_internal_func()`

---

## Gerald Components

### Flow
```
User DM → strfry relay → listener.py (WebSocket)
                              ↓
                         decrypt (NIP-44/NIP-17)
                              ↓
                         llm.py (LLM decides action)
                              ↓
                         publisher.py (response)
```

### listener.py
- Connects to local strfry: `ws://127.0.0.1:7777`
- Subscribes to NIP-44 (kind 4) and NIP-17 (kind 1059) DMs
- Only accepts from ALLOWED_PUBKEYS
- Uses seen_events.db for deduplication
- Thread-safe SQLite connections (one per thread)

### llm.py
- Uses `granite4:1b` via Ollama (port 11434)
- 2-prompt pattern for DUM tier (never 1 prompt):
  1. Intent prompt: Extract action + entities
  2. Reply prompt: Format in Gerald's voice
- Timeout: 300 seconds (old hardware)

### publisher.py
- Async note/DM sending
- Connects to wss://relay.primal.net

---

## DUM Tier Notes

**NEVER 1 PROMPT ON DUM TIER**

Small LLM models (granite 350m-1b) need help. Always use 2+ prompts.

```python
# 1. Intent: Extract what user wants
intent = extract_intent(user_prompt)  # {"action": "dm", "recipient": "alex"}

# 2. Execute skill
result = execute_skill(intent)

# 3. Format in Gerald's voice
reply = format_gerald_reply(result, message_hint)
```

---

## Testing

```bash
# Manual testing
cd /home/tugajoe/develop/dumclaw
source venv/bin/activate
bash start_dumclaw.sh

# Check logs
tail -f logs/listener.log

# Test base64 extraction
python -c "
from listener import extract_base64_file
result = extract_base64_file('data:image/png;base64,iVBORw0KGgo=')
print(result)
"
```

---

## Key Files

| Component | Files |
|-----------|-------|
| LLM | `llm.py`, `src/dumclaw/llm/ollama.py` |
| Nostr | `listener.py`, `publisher.py`, `nip44.py` |
| Config | `config.py`, `src/dumclaw/config/__init__.py` |
| Skills | `tools/skills/runtime/registry.py` |
| Memory | `src/dumclaw/memory/database.py` |
| Web UI | `src/dumclaw/ui/web.py` |

---

## Current Branch Status (gerald)

This branch focuses on DUM tier - making old computers do smart things via Nostr.

### Working
- [x] NIP-44/NIP-17 DM handling
- [x] Base64 file detection in DMs (64KB limit)
- [x] strfry relay with auto-restart
- [x] GMSTR cron-based posting
- [x] Blossom server at 127.0.0.1:3000

### Known Constraints
- LLM takes ~1 min to load on old hardware
- Use timeout 300 for Ollama calls
- Only text-based testing (no formal test suite)