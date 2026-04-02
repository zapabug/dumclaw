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

## 📋 Current Implementation

**See `docs/modediferentiations.md` for mode differentiation plan.**

Current focus:
- Phase 1: Skill Scope System
- Phase 2: Dum Mode (JSON output, two-cycle execution)
- Phase 3: Mode Routing

---

## 🔮 Future Implementations

### CVMI Integration (Phase 4)

- [ ] `network/cvmi_client.py` - CVMI CLI subprocess client
- [ ] Route to CVMI servers via Nostr
- [ ] Prompt structuring via remote service

### Memory Multi-Layer (Phase 5)

- [ ] `memory/multi_layer.py` - Separate layers per mode
- [ ] Session sharing between modes
- [ ] User-controlled sharing

### ContextVM MCP Marketplace

- [ ] Connect to Nostr MCP marketplace
- [ ] Purchase/rent skills via Lightning (CEP-8)
- [ ] `cvmi serve` exposing Dumclaw skills

---

## 🧪 Testing Checklist

- [ ] `dumclaw web` → UI loads → chat works
- [ ] Model display shows correct model (not "unknown")
- [ ] Model switching works per tier
- [ ] Tier switching restores tier-specific model
- [ ] Relay status loads from config
- [ ] Npub displays from config after init
- [ ] Memory search returns results
- [ ] Memories encrypted (bunker or local key)
- [ ] `dumclaw memory stats` → shows count
- [ ] `dumclaw bunker connect` → bunker flow works
- [ ] Settings modal npubs management works
- [ ] Custom endpoint chat works (PRO tier)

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
- [x] Caches contacts in `~/.dumclaw/contacts.json`)
- [x] On-demand sync when recipient not found

### Memory Layers (from WHY_DUMCLAW.md)

```
Layer 1: Recent Chat (last N messages) ✅
Layer 2: Vector Embeddings (semantic search) ✅
Layer 3: Long-term Facts (structured) ✅
Layer 4: Identity & Values (who is this person) ✅
```

---

## 📚 Future Ideas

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
- [ ] Memory inheritance (what gets passed on?)
- [ ] Voice simulation (optional, creepy but requested)

### Portable Identity
- [ ] ~/.dumclaw/ export (tar + gpg encrypt)
- [ ] ~/.dumclaw/ import
- [ ] Test: move Dumclaw from laptop to server

### Nice to Have
- [ ] Blossom server integration (media stays local)
- [ ] Nostr sync for memories (portable via relay)
- [ ] Offline mode with cached models

---

## ✅ Actually Working

### Core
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

### Mode Differentiation (In Progress)
- [ ] See `docs/modediferentiations.md`

### Remaining Testing
- [ ] Test full bunker connection flow end-to-end
- [ ] Test DM sending with real bunker
- [ ] Verify memory encryption works
