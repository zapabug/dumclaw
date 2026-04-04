# Ongoing

## BUG: JSON Output Not Parsed

**Issue:** Dumclaw outputs raw JSON instead of clean text:
```
{ "content": "Hello! To set the admin npub...", "type": "response" }
```

**Expected:** Just the content: `Hello! To set the admin npub...`

**Root Cause:** Unknown - needs investigation:
- Is Dum mode (`chat_dum`) being used?
- Is frontend Vue parsing JSON?
- Is backend returning raw LLM output?

**Status:** Need to test after restart/build

---

## Implemented (Needs User Testing)

### Memory System
- ✅ Fixed encryption bug - content now encrypted with AES-256-GCM before storage
- ✅ Added vector search using cosine similarity on embeddings
- ✅ Created `memory_search` skill for LLM
- ✅ Created `memory_store` skill for LLM
- ⚠️ Needs Ollama running to test

### Nostr Skills
- ✅ `send_dm` - Send encrypted DM to contact
- ✅ `reply_dm` - Reply to specific DM (needs event ID)
- ✅ `post_note` - Post public kind 1 note
- ⚠️ Needs testing with actual Nostr

### Admin Skills (admin_npub only)
- ✅ `add_allowed_npub` - Add npub to allowed list
- ✅ `remove_allowed_npub` - Remove npub from allowed list
- ✅ `list_allowed_npubs` - Show admin + allowed list
- ⚠️ Needs user testing

### Network Consolidation
- ✅ Created `client_relay.py` - unified DM listener
- ✅ Listens to **kind 44 only** (NIP-44, modern privacy standard)
- ✅ Filters by admin/allowed npubs
- ✅ Removed old `dm_listener.py` and `relay_manager.py`
- ✅ Updated `main.py` and `web.py` to use `connect_to_bunker()` directly
- ⚠️ Needs testing with actual bunker connection

### Skills Access Control
- ✅ `memory_search` - admin only
- ✅ `memory_store` - admin only
- ✅ `add_allowed_npub` - admin only
- ✅ `remove_allowed_npub` - admin only
- ✅ `list_allowed_npubs` - admin only

### Startup Sequence (Space Launch Style)
- ✅ Fixed broken relay import (relay_manager → client_relay)
- ✅ Added startup items: Loading config → Checking Nostr → Ollama listening
- ✅ Nostr marked done when 1+ relays connect
- ✅ Ollama check as final step
- ✅ Shows "ALL SYSTEMS CHECK ✓" when complete

### Session Management (On-Demand)
- ✅ Added `session` config (mode: on_demand/always_on, idle_timeout, keep_warm)
- ✅ Created `SessionManager` class with state machine (IDLE → WARMING → ACTIVE → COOLING)
- ✅ Added session API endpoints: GET/POST /api/session
- ✅ Added WebSocket session state updates
- ✅ Added CSS for session dot morphing (dot-idle, dot-active, dot-warming, dot-cooling)
- ✅ Added morphing text classes (morph-idle, morph-active, morph-warming, morph-cooling)
- ✅ Added CLI commands: `dumclaw session status/start/stop/mode`
- ⚠️ Needs testing

## Needs Testing

- [ ] Bunker connection (QR flow)
- [ ] Bunker reconnection after restart
- [ ] DM sending
- [ ] DM reception (kind 44 via client_relay)
- [ ] Memory search/store skills
- [ ] Admin skills (add/remove allowed npubs)
- [ ] Paste URI flow

## Files Changed

```
src/dumclaw/
├── network/
│   ├── client_relay.py    # NEW - unified DM listener
│   ├── dm_listener.py      # REMOVED
│   ├── relay_manager.py   # REMOVED
│   └── nip46.py          # Updated - uses connect_to_bunker
├── skills/
│   ├── memory.py          # NEW - memory_search, memory_store
│   ├── admin.py           # NEW - add/remove/list allowed
│   ├── nostr.py          # NEW - reply_dm, post_note
│   └── base.py           # Updated - admin_only flag
├── memory/
│   ├── database.py        # Updated - vector search
│   └── encrypted_store.py # Updated - actual encryption
└── main.py               # Updated - uses connect_to_bunker
```


## Cleanup Complete ✅

### web.py reduced from 4309 to 1574 lines
- Removed `_render_control_center()` method (2738 lines of embedded HTML)
- Simplified `_serve_vue_or_html()` - always serves Vue index
- Old HTML fallback removed

### Result
- `src/dumclaw/ui/web.py`: 1574 lines (was 4309)
- Vue frontend: `frontend/dist/` serves all UI

---

### Gaps Remaining

| Gap | Priority | Notes |
|-----|----------|-------|
| Cron job API connection | MEDIUM | Fetch cron jobs from /api/cron-jobs |
| Memory search results | MEDIUM | Connect to /api/memory/search |

---

## Merge Status (2024-03-31)

### Branches Merged
- ✅ `Web.py>vue` merged into `master`
- ✅ `origin/master` bug fixes incorporated

### Current State
- **Branch**: `master`
- **web.py**: 1618 lines (reduced from 4309)
- **Vue frontend**: `frontend/` directory with hot reload support
- **`run()` method**: Restored for DumclawWeb class

### Vue Frontend Components
- HomeView.vue - Main control center UI
- SettingsView.vue - Settings placeholder
- SetupView.vue - Setup placeholder
- RelayList.vue - Relay status component
- SettingsModal.vue - Settings modal

### CSS Porting Status
- ✅ All CSS from web.py lines 1562-2900 ported
- ✅ Ambient bars (top/bottom) using `.ambient-bar.top` + `body::after`
- ✅ Scanlines effect
- ✅ Tier-based glow effects
- ✅ Panel styling

### To Test
```bash
# Build Vue
cd frontend && bun run build

# Start Dumclaw
cd .. && python -m dumclaw.main web
```

### Pending Tests
- [ ] Web UI loads correctly
- [ ] API endpoints respond (/api/status, /api/system-stats)
- [ ] Tier switching works
- [ ] Ambient lighting changes per tier
- [ ] Conversation send/receive

---

## Mode Differentiation System

### Implemented ✅
- Phase 1.1-1.3: Category filtering, `get_skills_by_category()`
- Phase 2.1: Retry logic (2 retries on failure)
- Phase 3.1: JSON tool call instructions in system prompt
- Permission system: BLOCKED/CONFIRM/ALLOW levels
- Provider routing: Discovery vs response model separation
- Secret scanner: nsec, hex keys, API keys detected
- Context capping: 50K char limit
- Parallel execution: asyncio-based parallel tool calls

### Test Coverage (190 tests) ✅
- test_skills.py: Registry, execution, retry logic
- test_skill_base.py: SkillScope, SkillResult, BaseSkill
- test_agent.py: Agent loop, mode routing
- test_permissions.py: Permission levels, blocked/confirm/allow
- test_router.py: Provider routing, model tiers
- test_secret_scanner.py: Secret detection patterns
- test_context_cap.py: Context capping, truncation
- test_parallel_exec.py: Parallel tool execution
- test_dum_parser.py: DumOutputParser
- test_skill_retriever.py: SkillRetriever
- test_config.py: Config loading, defaults, persistence
- test_llm.py: Ollama client, model tier detection
- test_wizard.py: URI parsing, wizard helpers
- test_memory.py: MemoryDatabase SQLite storage
- test_network.py: NostrKeypair generation, serialization

### Still to add (Low Priority)
- Streaming tests (DELTA uses generator patterns)
- EncryptedMemoryStore tests (requires Ollama embed model)