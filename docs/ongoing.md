# Ongoing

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

---

## Vue Porting (1:1 from web.py)

Source: `src/dumclaw/ui/web.py` lines 1562+ (_render_control_center)

### Batch 1: CSS Variables & Global Styles (lines 1569-1722) ✅ DONE

**Files Modified:**
- `frontend/index.html` - Changed title to "DUMCLAW CONTROL CENTER"
- `frontend/src/style.css` - Already matches web.py

**Verification:**
- Title matches web.py line 1568 ✅
- CSS variables match web.py lines 1572-1589 ✅
- Font import matches web.py line 1570 ✅
- Scanline effect matches web.py lines 1605-1622 ✅
- Header styles match web.py lines 1631-1653 ✅
- Tier ambient colors match web.py lines 1655-1660 ✅
- Panel glow match web.py lines 1662-1680 ✅
- Top/bottom ambient bars - **Vue uses .ambient-bar.top element** (fix for gradient overflow)

**Note:** Gradient overflow fix applied - Vue uses fixed `.ambient-bar.top` element instead of `body::before` for top bar to prevent overflow issues.

### Batch 2: Tier Slider & Status Bar (lines 1724-1898) ✅ DONE

**Verification:**
- Tier slider styles match web.py lines 1724-1784 ✅
- Status bar styles match web.py lines 1786-1802 ✅
- Startup dot styles match web.py lines 1804-1840 ✅
- Session dot styles match web.py lines 1842-1872 ✅
- Morph text classes match web.py lines 1874-1892 ✅
- Animations (blink-text, pulse-dot) match web.py lines 1894-1902 ✅

**Note:** All tier slider and status bar CSS already present in style.css - exact 1:1 match.

### Batch 3: Main Grid & Panels (lines 1904-2061)
- Status: PENDING

### Batch 3: Main Grid & Panels (lines 1904-2061) ✅ DONE

**Files Modified:**
- `frontend/src/style.css` - Added relay list CSS (lines 2007-2061 from web.py)

**Verification:**
- Main grid layout match web.py lines 1904-1915 ✅
- Panel styles match web.py lines 1917-1939 ✅
- System monitor styles match web.py lines 1941-2005 ✅
- Relay list CSS (detailed) added web.py lines 2007-2061 ✅
- System overview styles match web.py lines 2063-2123 ✅
- Model selector styles match web.py lines 2125-2203 ✅

**Gap:** Relay list component not implemented - CSS added but no RelayList.vue component showing individual relays.

### Batch 4: System Overview & Model Selector (lines 2063-2199) ✅ DONE

**Verification:**
- System overview styles match web.py lines 2063-2123 ✅
- Model selector styles match web.py lines 2125-2203 ✅

**Note:** These were already in style.css - exact 1:1 match.

### Batch 5: Conversation Panel (lines 2327-2510) ✅ DONE

**Verification:**
- Conversation panel base styles match web.py lines 2327-2336 ✅
- Toggle button styles match web.py lines 2338-2349 ✅
- Memory search inline styles match web.py lines 2351-2378 ✅
- Input area + message input styles match web.py lines 2380-2433 ✅
- Message bubbles match web.py lines 2451-2471 ✅
- Memory search results match web.py lines 2473-2502 ✅
- Message role styles match web.py lines 2504-2510 ✅

### Batch 6: Cron Jobs Panel (lines 2206-2317) ✅ DONE

**Verification:**
- Cron tabs styles match web.py lines 2206-2229 ✅
- Cron list styles match web.py lines 2231-2261 ✅
- Cron badge styles match web.py lines 2263-2286 ✅
- Cron toggle styles match web.py lines 2288-2317 ✅

### Batch 7: Settings Button & Modal (lines 2512-2760) ✅ DONE

**Verification:**
- Settings button styles match web.py lines 2512-2533 ✅
- Modal overlay styles match web.py lines 2535-2551 ✅
- Modal header/tabs styles match web.py lines 2561-2620 ✅
- Modal tab active styles match web.py lines 2621-2660 ✅
- Settings groups (relays, filters, etc.) match web.py lines 2661-2760 ✅

### Batch 8: Modal Tab Content (lines 2593-2900)
- Status: Already covered in Batch 7 ✅

---

## CSS Porting Complete ✅

All CSS from web.py lines 1562-2900 has been ported 1:1 to `frontend/src/style.css`.

---

## Vue Components Ported

### RelayList.vue ✅ NEW
- Created `frontend/src/components/RelayList.vue`
- Shows individual relays with connected/error indicators
- Uses systemStore.relayList
- Integrated into HomeView.vue relay-status panel

### SettingsModal.vue ✅ NEW
- Created `frontend/src/components/SettingsModal.vue`
- 7 tabs: Relays, Filters, Bunker, Cloud, Privacy, Skills, Logs
- Uses CSS already ported from web.py
- Integrated into HomeView.vue (click settings button to open)

---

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
