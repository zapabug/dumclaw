DUMCLAW Web UI - Visual Layout
┌─────────────────────────────────────────────────────────────────┐
│  HEADER                                                         │
│  ═══════════════════════════════════════════════════════════════ │
│  DUMCLAW                                         LOCAL AI v2.0  │
└─────────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────────┐
│  STATUS BAR                                                      │
│  ● SESSION IDLE/ACTIVE/LOADING  │  TIER: DUM  │  UP: 0h 0m 0s  │
└─────────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────────┐
│  MAIN GRID                                                       │
│  ┌─────────────────┐ ┌──────┐ ┌─────────────────┐              │
│  │ SYSTEM MONITOR  │ │TIER  │ │ RELAY STATUS    │              │
│  │ [CPU/RAM GRAPH] │ │SLIDER│ │ ○ primal.net    │              │
│  │ RAM: --% CPU: --│ │ DUM  │ │ ○ nip17.com    │              │
│  │                 │ │AGENT │ └─────────────────┘              │
│  │                 │ │ PRO  │                                  │
│  ├─────────────────┴─┴──────┴──────────────────────────────────┤
│  │ SYSTEM OVERVIEW                                          │
│  │ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐       │
│  │ │ Model ▼  │ │ Memory   │ │ Skills   │ │ Npub     │       │
│  │ │ qwen2:1b │ │    0     │ │    2     │ │ abc123...│       │
│  │ └──────────┘ └──────────┘ └──────────┘ └──────────┘       │
│  ├──────────────────────────────────────────────────────────┤
│  │ CONVERSATION  [Search memories...🔍]                     │
│  │ ┌─────────────────────────────────────────────────────┐  │
│  │ │ [messages appear here]                               │  │
│  │ │                                                      │  │
│  │ └─────────────────────────────────────────────────────┘  │
│  │ [input field]                                    [SEND] │
│  ├──────────────────────────────────────────────────────────┤
│  │ CRON JOBS                                                │
│  │ ○ Daily Check-in (0 9 * * *)  [toggle]                  │
│  │ ○ Memory Sync (*/15 * * * *)  [toggle]                   │
│  └──────────────────────────────────────────────────────────┘
└─────────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────────┐
│  MODALS (overlay)                                               │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ SETTINGS MODAL                                           │  │
│  │ [Relays] [Filters] [BUNKER] [Cloud] [Privacy] [Skills] [Logs]    │  │
│  │                                                          │  │
│  │  Signing Mode: Bot Keys                                  │  │
│  │  Bunker URI: [bunker://...]                              │  │
│  │  Shield: [toggle]  Cloud Escalation: [toggle]           │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ SETUP/BUNKER MODAL (initial setup only)                  │  │
│  │  Step 1: Name your assistant                            │  │
│  │  Step 2: Choose persona                                 │  │
│  │  Step 3: Nostr setup                                    │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
API Endpoints
GET  /api/status           → Current status (model, tier, uptime)
GET  /api/session          → Current session state
POST /api/session/start    → Start session (load model)
POST /api/session/stop     → Stop session (unload model)
GET  /api/models           → Available Ollama models (filtered by tier)
POST /api/models/switch    → Switch model (saves to tier-specific key) ✅
POST /api/message          → Send message to LLM ✅
POST /api/tier             → Set tier (DUM/AGENT/PRO) ✅
GET  /api/cloud/settings   → Cloud provider config
POST /api/cloud/settings   → Save cloud provider config
GET  /api/cloud/test       → Test custom endpoint
GET  /api/relays           → Relay status (from config)
GET  /api/npubs            → Get npub info
POST /api/npub/toggle      → Toggle npub view (Dumclaw/Owner)
POST /api/security/add-npub → Add allowed npub
POST /api/security/remove-npub → Remove allowed npub
GET  /api/startup          → Startup sequence status
GET  /api/system-stats     → CPU/RAM stats
GET  /api/conversation     → Message history
GET  /api/memory/search   → Search memories
GET  /api/cron-jobs       → Cron jobs
WS   /ws                   → Real-time updates
