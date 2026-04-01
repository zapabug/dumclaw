# Dumclaw Agent Reference

> Read `docs/WHY_DUMCLAW.md` first for project philosophy.
> Read `docs/ongoing.md` for current implementation status.

## Philosophy

**"LLM is interface. Memory is intelligence."**

Modern models (granite4, qwen2.5, llama3.1) have native tool calling. The priority is memory retrieval and persistence, not skill routing.

## Build / Lint / Test Commands

```bash
# Install in development mode
pip install -e ".[dev]"

# Lint (Ruff: E, F, W, I, N, UP, B, C4)
ruff check src/
ruff check src/dumclaw/ui/web.py  # single file

# Auto-fix lint issues
ruff check src/ --fix

# Type check (strict mode, Python 3.11+)
mypy src/dumclaw/

# Run tests
pytest tests/
pytest tests/test_skills.py -v          # single test file
pytest tests/test_skills.py::test_set_admin -v  # single test

# CLI commands
python -m dumclaw.main status
python -m dumclaw.main config show
```

## Vue Frontend Workflow

```bash
# Development (runs separately from backend)
cd frontend
npm install              # Install dependencies (or bun install)
bun run dev              # Vite dev server (hot reload) - port 5173

# Production (Dumclaw serves static files)
cd frontend
npm run build           # or bun run build - outputs to frontend/dist/
cd ..                   # Back to dumclaw root
python -m dumclaw.main web   # Backend serves Vue at localhost:8080
```

### Vue Development vs Production
- **Dev mode**: `bun run dev` + `python -m dumclaw.main web` (two servers, hot reload)
- **Prod mode**: `npm run build` then `python -m dumclaw.main web` (one server)

## Code Style

### Ruff Configuration
- Line length: 100
- Target: Python 3.11
- Rules: E, F, W, I, N, UP, B, C4
- Exception: E501 (line too long) ignored

### Formatting Rules
- Single quotes for strings
- f-strings for string interpolation
- 4-space indentation (no tabs)
- Trailing commas in multi-line constructs
- Type hints required on all function signatures

### Import Order
```python
# stdlib
import asyncio
import json
import time
from pathlib import Path

# third-party
from nostr_sdk import Keys, EventBuilder, Kind
from fastapi import FastAPI

# local
from dumclaw.config import Config
from dumclaw.skills import execute_skill
```

### Naming Conventions
- Classes: `PascalCase` (e.g., `DumclawWeb`, `RelayManager`)
- Functions/methods: `snake_case` (e.g., `get_relays_json`, `_on_relay_event`)
- Constants: `UPPER_SNAKE_CASE` (e.g., `NIP46_KIND`, `MAX_RETRIES`)
- Private methods: `_leading_underscore`
- Type variables: `PascalCase` (e.g., `T`, `AnyStr`)

### Error Handling
- Use specific exceptions, not bare `except:`
- Log errors with context: `print(f"[Module] Error: {e}")`
- Return `None` on failure when appropriate
- Never expose secrets in error messages

### Async Patterns
```python
# Use asyncio.run() for top-level async
async def main():
    await some_async_function()

asyncio.run(main())

# For blocking code in async context, use asyncio.to_thread()
result = await asyncio.to_thread(blocking_function, arg)
```

## Key Files

| Component | File |
|-----------|------|
| Agent runtime | `src/dumclaw/runtime/agent.py` |
| LLM client | `src/dumclaw/llm/ollama.py` |
| Memory store | `src/dumclaw/memory/encrypted_store.py` |
| Config | `src/dumclaw/config/__init__.py` |
| Web UI (Backend) | `src/dumclaw/ui/web.py` |
| Web UI (Frontend) | `frontend/` |
| Client relay (DM listener) | `src/dumclaw/network/client_relay.py` |
| NIP-46 client | `src/dumclaw/network/nip46_client.py` |
| Skills | `src/dumclaw/skills/` |
| QR setup | `src/dumclaw/onboarding/wizard.py` |

### Skills Module

| Skill | Description | Access |
|-------|-------------|--------|
| `send_dm` | Send encrypted DM | Anyone |
| `reply_dm` | Reply to DM | Anyone |
| `post_note` | Post public note | Anyone |
| `set_admin_npub` | Set admin (first time) | Anyone |
| `memory_search` | Search memories | Admin only |
| `memory_store` | Store memory | Admin only |
| `add_allowed_npub` | Add allowed npub | Admin only |
| `remove_allowed_npub` | Remove allowed npub | Admin only |
| `list_allowed_npubs` | List allowed npubs | Admin only |

## Important Patterns

### NIP-46 Bunker Connection
```python
from dumclaw.network.nip46_client import connect_to_bunker

# Connect to bunker with saved config
bunker = await connect_to_bunker(
    bunker_pubkey,
    bunker_secret,
    relays  # list of relay URLs
)
if bunker:
    user_pubkey = await bunker.get_public_key()
    signed_event = await bunker.sign_event(event_json)
    await bunker.disconnect()
```

### Skill Execution
```python
from dumclaw.skills import execute_skill

result = await execute_skill("set_admin_npub", npub="npub1...")
if result.success:
    print(result.message)
```

### Config Access
```python
from dumclaw.config import Config

config = Config.load()
config.set("security.admin_npub", npub_value)
config.save()

value = config.get("signing.bunker_pubkey")
```

## Debugging Tips

- WebSocket errors: Check `websockets.exceptions.ConnectionClosedOK`
- NIP-44 encryption: Use `nip44_encrypt()` / `nip44_decrypt()` from nostr_sdk
- DM listening: Use `client_relay.py` for kind 44 DMs
- Relay connections: Use `test_bunker_connection.py` for NIP-46 debugging
- Config issues: Check `~/.config/dumclaw/config.toml` and `~/.dumclaw/`

## Documentation

| File | Purpose |
|------|---------|
| `docs/ongoing.md` | Current task status - implementation progress |
| `docs/build.md` | Source of truth - but only user-confirmed features |
| `docs/planning.md` | Future implementation plan |
| `docs/WHY_DUMCLAW.md` | Project philosophy |
| `docs/dumwebLayout.md` | Vue Web UI layout reference |
| `VISION.md` | Gerald as portable identity |

> **Important:** Only add to `docs/build.md` what has been user-confirmed working. Use `docs/ongoing.md` for implementations that need testing.
