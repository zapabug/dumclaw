# Dumclaw Agent Reference

> Read `docs/WHY_DUMCLAW.md` for philosophy.
> Read `docs/ongoing.md` for current work.
> Read `docs/build.md` for confirmed working features.

---

## Philosophy

**"LLM is interface. Memory is intelligence."**

Modern local models (granite4, qwen2.5, llama3.1) have native tool calling. Memory retrieval and persistence are priority.

---

## Build / Lint / Test Commands

```bash
# Install
pip install -e ".[dev]"

# Lint (Ruff: E, F, W, I, N, UP, B, C4)
ruff check src/
ruff check src/dumclaw/ui/web.py  # single file
ruff check src/ --fix             # auto-fix

# Type check (Python 3.11+)
mypy src/dumclaw/

# Tests
pytest tests/
pytest tests/test_skills.py -v          # single file
pytest tests/test_skills.py::test_name -v  # single test

# Run web UI
python -m dumclaw.main web

# CLI
python -m dumclaw.main status
python -m dumclaw.main config show

# NIP-46 testing
python test_bunker_connection.py connection  # test bunker
python test_bunker_connection.py admin       # test Amber signing
```

---

## Code Style

### Ruff
- Line length: 100
- Target: Python 3.11
- Rules: E, F, W, I, N, UP, B, C4
- E501 (line too long) ignored

### Formatting
- Single quotes for strings
- f-strings for interpolation
- 4-space indentation (no tabs)
- Trailing commas in multi-line
- Type hints required on all functions

### Import Order
```python
# stdlib
import asyncio
import json
from pathlib import Path

# third-party
from nostr_sdk import Keys, EventBuilder, Kind
import websockets

# local
from dumclaw.config import Config
from dumclaw.skills import execute_skill
```

### Naming
| Type | Convention | Example |
|------|-----------|---------|
| Classes | PascalCase | `DumclawWeb`, `RelayManager` |
| Functions/methods | snake_case | `get_relays_json`, `_on_relay_event` |
| Constants | UPPER_SNAKE_CASE | `NIP46_KIND`, `MAX_RETRIES` |
| Private methods | `_leading_underscore` | `_connect_relay` |
| Type variables | PascalCase | `T`, `AnyStr` |

### Error Handling
- Use specific exceptions, not bare `except:`
- Log errors: `print(f"[Module] Error: {e}")`
- Return `None` on failure when appropriate
- Never expose secrets in errors

### Async Patterns
```python
# Top-level async
async def main():
    await some_async_function()

asyncio.run(main())

# Blocking in async
result = await asyncio.to_thread(blocking_function, arg)
```

---

## Key Files

| Component | File |
|-----------|------|
| NIP-46 client | `src/dumclaw/network/nip46_client.py` |
| Relay manager | `src/dumclaw/network/relay_manager.py` |
| Skills module | `src/dumclaw/skills/` |
| Web UI | `src/dumclaw/ui/web.py` |
| Ollama client | `src/dumclaw/llm/ollama.py` |
| Config | `src/dumclaw/config/__init__.py` |
| Wizard | `src/dumclaw/onboarding/wizard.py` |

---

## Important Patterns

### NIP-46 Bunker
```python
from dumclaw.network.nip46_client import connect_to_bunker

bunker = await connect_to_bunker(bunker_pubkey, passphrase, relays)
if bunker:
    user_pubkey = await bunker.get_public_key()
    signed_event = await bunker.sign_event(event_json)
    await bunker.disconnect()
```

### Tool Calling (Ollama 2024-2026)
```python
from dumclaw.skills import get_tools_functions, initialize_skills

initialize_skills()
tools = get_tools_functions()  # Returns Python functions with signatures
client.chat(model="qwen3:8b", messages=messages, tools=tools)
```

### Skill Execution
```python
from dumclaw.skills import execute_skill

result = await execute_skill("set_admin_npub", npub="npub1...")
if result.success:
    print(result.message)
```

### Config
```python
from dumclaw.config import Config

config = Config.load()
config.set("security.admin_npub", npub_value)
config.save()
```

---

## Debugging

- **WebSocket closes**: Check `websockets.exceptions.ConnectionClosedOK`
- **NIP-44**: Use `nip44_encrypt()` / `nip44_decrypt()` from nostr_sdk
- **Config location**: `~/.config/dumclaw/config.toml` and `~/.dumclaw/`
- **Testing bunker**: Use `test_bunker_connection.py`
- **Ollama not running**: `ollama list` to check, `ollama serve` to start

---

## Workflow

1. **Before coding**: Read `docs/ongoing.md` to know what's happening
2. **Implement**: Work in `src/dumclaw/`
3. **Lint**: Run `ruff check src/ --fix`
4. **Test**: Test manually before marking done
5. **Done**: Update `docs/ongoing.md` → move to `docs/build.md`

---

## Documentation

| File | Purpose |
|------|---------|
| `docs/ongoing.md` | Current work, testing, findings |
| `docs/build.md` | Confirmed working features |
| `docs/planning.md` | Backlog, future ideas |
| `docs/ollama.md` | Ollama integration reference |
| `VISION.md` | Gerald as portable identity |
