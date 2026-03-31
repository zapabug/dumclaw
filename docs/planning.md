# Dumclaw Planning

> **For agents:** This is the backlog/future ideas. Update as you work.
> Move items to build.md when implemented.

---

## 🔴 Current Reality Check

**Philosophy: "LLM is interface. Memory is intelligence."**

| Component | Status | Notes |
|-----------|--------|-------|
| Web UI | ✅ Done | npub toggle, VRAM graph, settings modal, cloud tab |
| CLI | ✅ Done | All commands wired |
| Wizard | ✅ Done | Arrow-key menus, QR code, 3-step flow |
| LLM Module | ✅ Done | OllamaClient with lazy imports, local/cloud filters |
| LLM Detection | ✅ Done | Auto-detect providers, recommend models |
| GPU Detection | ✅ Done | pynvml + nvidia-smi fallback |
| Memory Storage | ✅ Done | SQLite 3-layer + AES-256-GCM |
| Security | ✅ Done | allowed_npubs, owner_npub |
| Nostr Keys | ✅ Done | NostrKeypair, Nip46Signer |
| Tier System | ✅ Done | DUM/AGENT/PRO with per-tier model selection |
| Cloud Settings | ✅ Done | Routstr default, custom endpoint config |
| Chat Processing | ✅ Done | Direct Ollama fallback when no agent |
| Relay Config | ✅ Done | Loads from config, hides panel if empty |
| Session Management | ✅ Done | On-demand with morphing text |

---

## New Priority: Testing & Polish

**Core implementation complete. Testing and UX improvements next.**

### Testing Checklist

- [x] `dumclaw web` → UI loads → chat works
- [x] Model display shows correct model (not "unknown")
- [x] Model switching works per tier
- [x] Tier switching restores tier-specific model
- [x] Relay status loads from config
- [x] Npub displays from config after init
- [x] Memory search returns results
- [x] Memories encrypted (bunker or local key)
- [x] `dumclaw memory stats` → shows count
- [x] `dumclaw bunker connect` → bunker flow works (button wired, needs real bunker)
- [x] Settings modal npubs management works
- [x] Custom endpoint chat works (PRO tier)

### DM Skill System

- [x] DMSkill implemented (`skills/dm.py`)
- [x] Contact validation (only contacts from Kind 3 can receive DMs)
- [x] Admin fallback (if no recipient, DM goes to admin_npub)
- [x] Pending DM queue (`~/.dumclaw/pending_dms.json`)
- [x] Retry mechanism (`dumclaw dm retry`)
- [x] CLI commands (`contacts sync`, `contacts list`, `dm send`, `dm retry`, `dm pending`)
- [x] Web UI `/api/dm` endpoint uses DMSkill

### Contacts System

- [x] ContactsManager (`contacts.py`)
- [x] Fetches Kind 3 events from admin's pubkey
- [x] Caches contacts in `~/.dumclaw/contacts.json`
- [x] On-demand sync when recipient not found

### Memory Layers (from WHY_DUMCLAW.md)

```
Layer 1: Recent Chat (last N messages) ✅
Layer 2: Vector Embeddings (semantic search) ✅
Layer 3: Long-term Facts (structured) ✅
Layer 4: Identity & Values (who is this person) ✅
```

---

## ✅ Completed Sprint: Core Foundation

**All Days 1-6 complete. See build.md for details.**

- [x] Network Layer (NostrKeypair, Nip46Signer)
- [x] Runtime Layer (ModelDetector, DumclawAgent)
- [x] Memory Layer (SQLite 3-layer + AES-256-GCM encryption)
- [x] Wiring (wizard, main.py)
- [x] Security & UI (allowed_npubs, npub toggle)
- [x] LLM Provider Detection (auto-detect, model recommendations)
- [x] GPU Detection (pynvml + nvidia-smi)

**Remaining Testing:**
- [ ] `dumclaw init` → wizard runs
- [ ] `dumclaw web` → chat works
- [ ] `dumclaw memory stats` → shows count
- [ ] Bunker connection flow

---

## Skill System Redesign

Old thinking: Route message → execute skill
New thinking: LLM has tools defined → native function calling

- [ ] Define tools as JSON schema (weather, dm, post, memory_search)
- [ ] Pass tools to Ollama chat() call
- [ ] Agent loop until no more tool_calls
- [ ] Skills become function definitions, not separate modules

---

## Portable Identity

- [ ] ~/.dumclaw/ export (tar + gpg encrypt)
- [ ] ~/.dumclaw/ import
- [ ] Test: move Dumclaw from laptop to server

---

## Ideas / Brainstorm

### Memory Features
- [ ] Memory consolidation (summarize old conversations)
- [ ] Memory tagging (mark important moments)
- [ ] Memory sharing (what do you want family to see?)
- [ ] Memory timeline (visual history)

### Dumclaw Features
- [ ] "Remember when..." command
- [ ] Memory preview on startup
- [ ] Auto-summarize daily interactions
- [ ] Personality traits extraction

### Elder Use Case
- [ ] Family access to Gerald
- [ ] Memory inheritance (what gets passed on)
- [ ] Voice simulation (optional, creepy but requested)

---

## Nice to Have

- [ ] Blossom server integration (media stays local)
- [ ] Nostr sync for memories (portable via relay)
- [ ] Offline mode with cached models

---

## ✅ Actually Working

### Core (Days 1-6)
- [x] Web UI (`ui/web.py`) - FastAPI + HTML/CSS/JS
- [x] CLI (`main.py`) - All commands wired
- [x] Config system (`config/__init__.py`) - TOML
- [x] Wizard (`onboarding/wizard.py`) - Arrow-key menus, QR code
- [x] LLM client (`llm/ollama.py`) - Ollama + lazy imports
- [x] Custom LLM client (`llm/custom.py`) - OpenAI-compatible for PRO tier
- [x] LLM detection (`llm/provider.py`) - Auto-detect + GPU monitoring
- [x] Memory (`memory/`) - SQLite + embeddings + encryption
- [x] Network (`network/`) - NostrKeypair, Nip46Signer, NIP-46 Client
- [x] Runtime (`runtime/`) - ModelDetector, DumclawAgent
- [x] Skills (`skills/`) - BaseSkill, DMSkill
- [x] Contacts (`contacts.py`) - ContactsManager

### Future Ideas
- [ ] Native tool calling (LLM has tools defined)
- [ ] Portable identity (export/import ~/.dumclaw/)
- [ ] Memory consolidation (summarize old conversations)
- [ ] Nostr sync for memories (portable via relay)
- [ ] Blossom server integration (media stays local)

### Remaining Testing
- [ ] Test full bunker connection flow end-to-end
- [ ] Test DM sending with real bunker
- [ ] Verify memory encryption works
