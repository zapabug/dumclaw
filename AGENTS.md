# Dumclaw Agent Reference

> **Primary task:** Make Gerald work reliably.
> Secondary task: DUM tier orchestration (future work).

---

## Philosophy

**"LLM is interface. Memory is intelligence."**

Modern models have native tool calling. The priority is memory retrieval, not skill routing.

---

## Quick Commands

```bash
# Install dependencies
cd /home/tugajoe/develop/dumclaw
source venv/bin/activate
pip install -e ".[dev]"

# Lint
ruff check src/

# Type check
mypy src/dumclaw/

# Run Dumclaw (starts strfry relay and monitor)
cd /home/tugajoe/develop/dumclaw && bash start_dumclaw.sh

# Run GMSTR manually
python -u skills/gmstr/gmstr.py gm    # good morning
python -u skills/gmstr/gmstr.py gn    # good night

# GMSTR cron (add to crontab -e)
# 0 9,21 * * * /home/tugajoe/develop/dumclaw/skills/gmstr/gmstr_cron.sh
```

---

## Project Structure

```
/home/tugajoe/develop/dumclaw/
├── listener.py          # WebSocket client - receives DMs via strfry
├── publisher.py         # Async note/DM sending
├── llm.py               # Gerald brain - 2-prompt pattern (intent + reply)
├── strfry_monitor.py   # Auto-restart strfry and listener
├── config.py            # Keys and config
├── start_dumclaw.sh     # Orchestrates: strfry, strfry_monitor
│
├── src/dumclaw/         # V2 modular system (not yet connected)
│   ├── llm/             # LLM module
│   ├── memory/          # Memory system
│   ├── network/         # Nostr keys, NIP-46
│   ├── runtime/        # Agent, tier detection
│   └── ui/             # Web UI
│
├── tools/skills/        # Modular skills (discoverable)
│   ├── runtime/         # Registry, controller, executor
│   ├── weather/        # Weather skill
│   ├── nostr_dm/       # DM skill
│   └── nostr_note/     # Note skill
│
├── skills/gmstr/        # GMSTR skill (cron-based)
│   ├── gmstr.py        # Main logic (2-prompt: intent + reply)
│   └── gmstr_cron.sh   # Cron script (preferred over scheduler.py)
│
└── venv/               # Python virtual environment
```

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
                         publisher.py (send response)
```

### listener.py
- Connects to local strfry: `ws://127.0.0.1:7777`
- Subscribes to NIP-44 (kind 4) and NIP-17 (kind 1059) DMs
- Only accepts from ALLOWED_PUBKEYS
- Uses seen_events.db for deduplication
- Enqueues commands for processing

### bridge.py (DEPRECATED - no longer needed)
- Was used to republish DMs from public relay to local strfry
- No longer needed since strfry policy.py filters at relay level
- Can be safely removed

### publisher.py
- Async note/DM sending
- Connects to wss://relay.primal.net

### llm.py
- Uses `granite4:1b` via Ollama (port 11434)
- Gerald persona: grumpy, sarcastic, reluctant assistant
- Tool routing: reply, note, weather, dm
- 3 retries with exponential backoff

---

## Gmstr Skill

GMSTR posts gm/gn (good morning/good night) to Nostr twice daily.

### Flow
```
1. Fetch admin posts (last 12h via websocat)
2. Gerald LLM analyzes posts for sentiment
3. Generate gm/gn text based on vibe
4. Post to Nostr
```

### Cron Setup
```bash
# Add to crontab (crontab -e):
0 9,21 * * * /home/tugajoe/develop/dumclaw/skills/gmstr/gmstr_cron.sh >> /home/tugajoe/develop/dumclaw/logs/gmstr.log 2>&1
```

### Testing
```bash
cd /home/tugajoe/develop/dumclaw
source venv/bin/activate
python -u skills/gmstr/gmstr.py gm
```

---

## DUM Tier Notes

**Models:** granite4:1b (current), granite 350m (planned)

**Goal:** Turn old devices into slow but working LLM-capable local AI agents.

### NEVER 1 PROMPT ON DUM TIER

Small LLM models (granite 350m-1b) need help. Always use 2+ prompts:

**2-Prompt Pattern:**
```
1. Intent Prompt: Extract intent + entities (action, recipient, message_hint)
2. Reply Prompt: Format result in Gerald's voice using message_hint
```

**Example flow:**
```
User: "send a dm to alex saying hello"

Intent LLM → {"action": "dm", "recipient": "alex", "message_hint": "hello"}
Execute → send_dm_to("alex", "hello")
Reply LLM → "Ugh. Another human wants me to message alex. Fine. DM sent. ⚡️"
```

### strfry_monitor.py

Auto-restart script that keeps Gerald running:
- Monitors strfry relay (process + port)
- Auto-restarts strfry if it dies
- Auto-restarts listener.py if it dies
- Logs to `logs/strfry_monitor.log`

Run via: `bash start_dumclaw.sh` (starts strfry + strfry_monitor.py)

---

## Code Style

- **Ruff:** line-length 100, rules: E, F, W, I, N, UP, B, C4
- **MyPy:** strict mode, Python 3.11
- **Type hints:** Required
- **Formatting:** 4-space indent, f-strings, single quotes
- **Imports:** stdlib → third-party → local

---

## Current Status

### Working
- [x] listener.py - receives DMs from strfry
- [x] publisher.py - sends notes/DMs
- [x] llm.py - Ollama calls with Gerald persona (2-prompt pattern)
- [x] strfry relay with auto-restart via strfry_monitor.py
- [x] GMSTR via system crontab (gmstr_cron.sh)
- [x] Gmstr posts to Nostr (needs admin posts on relay)

### Known Issues
- Relay timeouts on public relays (use local strfry)
- Only 1 post found on public relays for admin (ODELL)
- No formal tests - manual testing only

### PC Constraints
- LLM takes ~1 min to load on old hardware
- Use timeout 300 for Ollama calls

---

## Testing

**Manual testing approach:**

```bash
# Test full Gerald flow
cd /home/tugajoe/develop/dumclaw
source venv/bin/activate
bash start_dumclaw.sh

# Check logs
tail -f logs/listener.log
tail -f logs/bridge.log

# Test GMSTR
python -u skills/gmstr/gmstr.py gm
```

**Log locations:**
- `logs/listener.log` - DM processing
- `logs/bridge.log` - Bridge status
- `logs/gmstr.log` - GMSTR runs
- `logs/strfry_relay.log` - Local relay

---

## Key Files

| Component | Files |
|-----------|-------|
| LLM | `llm.py`, `src/dumclaw/llm/ollama.py` |
| Nostr | `listener.py`, `bridge.py`, `publisher.py` |
| Config | `config.py`, `src/dumclaw/config/__init__.py` |
| Skills | `tools/skills/runtime/registry.py`, `skills/gmstr/gmstr.py` |
| Memory | `src/dumclaw/memory/database.py` |
| Web UI | `src/dumclaw/ui/web.py` |