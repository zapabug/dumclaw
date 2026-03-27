# Dumclaw v2 - Implementation Plan

> **Version:** 2.1  
> **Last Updated:** 2026-03-25  
> **Status:** ✅ LLM INTEGRATION COMPLETE

## Nostr Implementation (v2.1)

### Changes
- **nostr-sdk** for proper event signing (replaces manual ECDSA)
- **NIP-44** encryption for DMs (NIP-04 deprecated)
- **Multi-relay** publishing for redundancy
- **NIP-46** remote signer support (user-controlled signing)
- **LLM integration** for message processing

### Files Updated
- `src/dumclaw/network/nip46.py` - NEW: NIP-46 remote signer client
- `src/dumclaw/network/nostr_client.py` - Integrated Nip46Signer for NIP-46 mode
- `src/dumclaw/network/keys.py` - Fixed nostr-sdk API compatibility
- `src/dumclaw/config/__init__.py` - Added signing mode config
- `src/dumclaw/runtime/agent.py` - Integrated NostrClient + LLM
- `src/dumclaw/main.py` - Added `signer` CLI commands

### NIP-46 Implementation Notes
- **Critical bug fixed**: `sign_event` params must be JSON strings, not dicts
- Supports both `bunker://` and `nostrconnect://` URI formats
- Multi-relay support for redundancy
- Persistent connection state with save/load
- CLI commands: `dumclaw signer connect`, `signer status`, `signer reset`

### LLM Integration
- Ollama client integration for local inference
- DM handling with LLM response generation
- Conversation history maintained in session
- System prompt for Dumclaw persona

### Key Discovery (Snippet 001)
See `snippets/001_nip46_sign_event_params.md` for detailed NIP-46 implementation guide.

---

---

## Executive Summary

Dumclaw v2 transforms from a proof-of-concept Nostr bot into a **local-first AI agent platform** that learns from users, preserves privacy by default, and connects to the ContextVM ecosystem for shared knowledge and skills.

### Key Differentiators

- **Privacy by default**: Only Dumclaw's npub is shared; user identity is always shielded
- **Cumulative learning**: Every interaction is embedded and preserved across device migrations
- **ContextVM integration**: Access to decentralized skill marketplace with CEP-8 payments
- **Three-tier architecture**: Scales from 1B to 7B+ models with appropriate orchestration
- **Relay-level security**: Optional strfry for advanced users wanting maximum protection

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              DUMCLAW v2                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │                        USER LAYER (Shielded)                          │  │
│  │                                                                        │  │
│  │   ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐              │  │
│  │   │  Web    │  │  CLI    │  │  Nostr  │  │ Mobile  │              │  │
│  │   │  UI     │  │         │  │   DM    │  │ (future)│              │  │
│  │   └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘              │  │
│  │        └────────────┴─────────────┴─────────────┘                    │  │
│  │                              │                                         │  │
│  │              User's npub NEVER exposed                                │  │
│  └──────────────────────────────┼─────────────────────────────────────────┘  │
│                                 │                                            │
│                                 ▼                                            │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │                     AGENT LAYER (Dumclaw's Identity)                  │  │
│  │                                                                        │  │
│  │   ┌─────────────────────────────────────────────────────────────┐   │  │
│  │   │              Gerald (Agent Runtime)                          │   │  │
│  │   │                                                              │   │  │
│  │   │   • Nostr npub: 63-character public key (SHARED)           │   │  │
│  │   │   • Receives via NIP-17 gift wraps                         │   │  │
│  │   │   • Decrypts internally with ephemeral keys                │   │  │
│  │   │   • User identity never leaves device                       │   │  │
│  │   └─────────────────────────────────────────────────────────────┘   │  │
│  │                                                                        │  │
│  └──────────────────────────────┬────────────────────────────────────────┘  │
│                                 │                                           │
│                                 ▼                                           │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │                       INFERENCE LAYER                                  │  │
│  │                                                                        │  │
│  │   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐           │  │
│  │   │   DUMCLAW    │   │  DUMBCLAW   │   │DUMBCLAW PRO │           │  │
│  │   │    <7B       │   │    7B+      │   │   Hybrid    │           │  │
│  │   │ Multi-call   │   │ Semi-auto   │   │Local+Cloud  │           │  │
│  │   └──────────────┘   └──────────────┘   └──────────────┘           │  │
│  │                                                                        │  │
│  └──────────────────────────────┬────────────────────────────────────────┘  │
│                                 │                                           │
│  ┌─────────────────────────────┴─────────────────────────────────────────┐  │
│  │                       SKILL LAYER                                     │  │
│  │                                                                        │  │
│  │   ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐           │  │
│  │   │  Local   │  │  CVMI    │  │ ClawHub  │  │ContextVM │           │  │
│  │   │ skills/  │  │ Explore  │  │ (NIP-89) │  │Marketplace│           │  │
│  │   └──────────┘  └──────────┘  └──────────┘  └──────────┘           │  │
│  │                                                                        │  │
│  └────────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Privacy Model (CRITICAL)

### The Shield

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         PRIVACY SHIELD ARCHITECTURE                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   USER'S DEVICE                                                             │
│   ┌───────────────────────────────────────────────────────────────────┐    │
│   │                                                                    │    │
│   │   User npub: npub1abc123... (NEVER LEAVES DEVICE)                │    │
│   │                                                                    │    │
│   │   ┌──────────────────────────────────────────────────────────┐   │    │
│   │   │                     DUMCLAW AGENT                          │   │    │
│   │   │                                                            │   │    │
│   │   │   Dumclaw npub: npub1xyz789... (SHARED WITH WORLD)       │   │    │
│   │   │                                                            │   │    │
│   │   │   ┌─────────────────┐     ┌─────────────────┐           │   │    │
│   │   │   │  Gift Wrap      │────▶│  Decrypt        │           │   │    │
│   │   │   │  (NIP-17)       │     │  (ephemeral key)│           │   │    │
│   │   │   └─────────────────┘     └────────┬────────┘           │   │    │
│   │   │                                     │                      │   │    │
│   │   │                                     ▼                      │   │    │
│   │   │                          ┌─────────────────┐             │   │    │
│   │   │                          │  LLM Processing │             │   │    │
│   │   │                          │  (user content) │             │   │    │
│   │   │                          └─────────────────┘             │   │    │
│   │   │                                                            │   │    │
│   │   └────────────────────────────────────────────────────────────┘   │    │
│   │                                                                    │    │
│   └───────────────────────────────────────────────────────────────────┘    │
│                                                                              │
│   OUTGOING (from Dumclaw npub)                                              │
│   ┌───────────────────────────────────────────────────────────────────┐    │
│   │                                                                    │    │
│   │   • Public notes (kind:1)                                         │    │
│   │   • DMs to other Dumclaw agents                                   │    │
│   │   • ContextVM queries (Dumclaw npub only)                         │    │
│   │   • Published workarounds (Dumclaw npub only)                     │    │
│   │                                                                    │    │
│   │   NEVER: user's npub, user's contacts, user's behavioral patterns   │    │
│   │                                                                    │    │
│   └───────────────────────────────────────────────────────────────────┘    │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### What Stays Local

| Data | Location | Shared? |
|------|----------|---------|
| User's Nostr npub | Local only | **NEVER** |
| User's contact list | Local only | **NEVER** |
| User's conversation history | Local only | **NEVER** |
| User's behavioral patterns | Local only | **NEVER** |
| User's memories/embeddings | Local only | **NEVER** |
| User's wallet seed | Local only | **NEVER** |

### What Dumclaw Shares

| Data | Purpose | Public? |
|------|---------|---------|
| Dumclaw's npub | Agent identity | Yes |
| Published workarounds | ContextVM marketplace | Via CVM relay |
| Skill announcements (NIP-89) | Skill discovery | Via relays |
| ContextVM queries | Marketplace access | Via CVM relay |

---

## Relay-Level Filtering (Advanced)

For advanced users who want maximum security and minimal resource usage, Dumclaw supports running a **local strfry relay** with relay-level filtering policies.

### Why Relay-Level Filtering?

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     STRFRY RELAY ARCHITECTURE                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   PUBLIC RELAYS                                                             │
│   ┌───────────────────────────────────────────────────────────────────┐    │
│   │  wss://relay.snort.social  │  wss://relay.damus.io  │  ...        │    │
│   └─────────────────────────────────┬───────────────────────────────────┘    │
│                                     │                                        │
│                                     │ sync                                   │
│                                     ▼                                        │
│   ┌───────────────────────────────────────────────────────────────────┐    │
│   │                      STRFRY (LOCAL RELAY)                          │    │
│   │                                                                    │    │
│   │   ┌─────────────────────────────────────────────────────────────┐ │    │
│   │   │                    POLICY ENGINE                              │ │    │
│   │   │                                                              │ │    │
│   │   │   • Whitelist: only allowed npubs                          │ │    │
│   │   │   • Kind restrictions: only 4, 1059, 14...                  │ │    │
│   │   │   • Spam rejection                                          │ │    │
│   │   │   • Rate limiting                                           │ │    │
│   │   │   • #p tag filtering for gift wraps                         │ │    │
│   │   └─────────────────────────────────────────────────────────────┘ │    │
│   │                                                                    │    │
│   │   Only authorized events reach:                                    │    │
│   │   → LMDB (small, clean)                                           │    │
│   │   → WebSocket listeners                                            │    │
│   │                                                                    │    │
│   └──────────────────────────────┬──────────────────────────────────────┘    │
│                                  │                                          │
│                                  │ filtered stream                          │
│                                  ▼                                          │
│   ┌───────────────────────────────────────────────────────────────────┐    │
│   │                         DUMCLAW                                     │    │
│   │                                                                    │    │
│   │   • listener.py receives only pre-filtered events                   │    │
│   │   • Minimal CPU/disk usage                                         │    │
│   │   • Defense in depth: strfry blocks before decrypt attempt         │    │
│   │                                                                    │    │
│   └───────────────────────────────────────────────────────────────────┘    │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Benefits

| Benefit | Description |
|---------|-------------|
| **Stronger security** | Relay-level policy rejects bad events before they reach the client. Malicious actors cannot flood with unauthorized DMs. |
| **Lower resource usage** | Old hardware only receives/stores/processes events from whitelisted pubkeys. No bandwidth wasted on spam. |
| **No storage bloat** | strfry only keeps what policy allows → seen_events.db stays clean and tiny. |
| **Better performance** | Fewer events = faster WebSocket handling, quicker EOSE, less backlog. |
| **Central management** | One policy file → all clients automatically protected. |
| **No client complexity** | Don't need rate-limiting or keyword filters in Python. |

### Configuration

Users can enable strfry integration during onboarding:

```
┌─────────────────────────────────────────────────────────────────┐
│                    RELAY CONFIGURATION                            │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  [ ] Standard Mode                                               │
│      Use public relays directly (simpler setup)                   │
│                                                                  │
│  [x] Advanced Mode (Recommended for power users)                │
│      Run local strfry relay with relay-level filtering          │
│                                                                  │
│      ┌────────────────────────────────────────────────────┐      │
│      │  Strfry Configuration:                             │      │
│      │                                                    │      │
│      │  [x] Whitelist allowed npubs only                │      │
│      │  [x] Block spam and scams                         │      │
│      │  [x] Kind restrictions (DMs only)                  │      │
│      │  [x] Rate limiting                                │      │
│      │                                                    │      │
│      │  Sync from public relays:                         │      │
│      │  [x] relay.snort.social                           │      │
│      │  [ ] relay.damus.io                               │      │
│      │  [+ Add custom relay]                             │      │
│      └────────────────────────────────────────────────────┘      │
│                                                                  │
│  See docs/why_strfry for detailed explanation                    │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Strfry Policy Example

```javascript
// strfry-policy.js
export default {
  // Only allow events from whitelisted pubkeys
  whitelistedPubkeys: [
    'npub1allowed1...',
    'npub1allowed2...',
  ],
  
  // Only allow specific event kinds
  allowedKinds: [4, 14, 1059, 1], // encrypted DMs, reactions, gift wraps, public notes
  
  // Reject events with spam keywords
  spamKeywords: ['free bitcoin', 'click here', ...],
  
  // Rate limiting
  rateLimit: {
    eventsPerMinute: 10,
    eventsPerHour: 100,
  },
  
  // Only accept gift wraps targeting our pubkey
  giftWrapFilter: {
    requiresPTag: true, // must have #p tag with our pubkey
  },
};
```

---

## Three-Tier Runtime

### Tier Comparison

| Feature | Dumclaw | Dumbclaw | Dumbclaw Pro |
|---------|---------|----------|--------------|
| Model size | <7B | 7B-13B | Any |
| Example | granite4:1b | llama3.2:7b | Any + cloud |
| Orchestration | Multi-call | Single-call + tools | Smart routing |
| Embedding | Scheduled idle | Smart trigger | Always-on |
| ContextVM | Local first | Full access | Full + payments |
| Privacy shield | Always | Optional | Always |
| Max context | 8K-32K | 32K-128K | Variable |

### Multi-Call Orchestration (Dumclaw Tier)

For models <7B, complex tasks are broken into multiple LLM calls:

```
User: "check alice's status and tell her the weather"

┌─────────────────────────────────────────────────────────────────┐
│ Call 1: Intent Decomposition (small model)                       │
│                                                                  │
│ Input:  "check alice's status and tell her the weather"          │
│ Output: {"tasks": ["check_presence(alice)", "get_weather()",     │
│                    "send_dm(alice, weather)]}                   │
└─────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│ Execution: Runtime validates and executes each step               │
│                                                                  │
│ Step 1: check_presence("alice")  → {"status": "online"}        │
│ Step 2: get_weather()             → {"temp": 22, "conditions": "sunny"}│
│ Step 3: send_dm("alice", "Weather is sunny and 22°C")           │
└─────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│ Call 2: Persona Response (small model)                           │
│                                                                  │
│ Input:  "Tasks completed: alice is online, weather sent"         │
│ Output: "yeah she's around. told her about the weather."         │
└─────────────────────────────────────────────────────────────────┘
```

---

## Memory & Learning System

### Three-Layer Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    MEMORY LAYERS                                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  LAYER 1: RAW INTERACTIONS                                       │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  id | timestamp | session | user_msg | agent_resp        │    │
│  │  | intent | tools | success | embedding_id               │    │
│  └─────────────────────────────────────────────────────────┘    │
│                           │                                     │
│                           ▼                                     │
│  LAYER 2: VECTOR EMBEDDINGS (nomic-embed-text)                   │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  id | interaction_id | vector(768) | model | content_hash│    │
│  └─────────────────────────────────────────────────────────┘    │
│                           │                                     │
│                           ▼                                     │
│  LAYER 3: EXTRACTED WISDOM                                       │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  workarounds | snippets | preferences | domain_tags      │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Embedding Pipeline

Due to the single-model constraint, embeddings run only during idle time:

- **Scheduled**: Cron-style (e.g., every night at 2am)
- **Habit-learned**: Learns when user is typically idle
- **Smart trigger**: LLM decides if model is 7B+

### Workarounds Database

Workarounds discovered during interactions can be:
- Stored locally for future reference
- Published to ContextVM marketplace for sats
- Exported in CVMI-compatible format for other agents

---

## ContextVM Integration

### Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    DUMCLAW ↔ CONTEXTVM                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│   DUMCLAW AGENT                                                  │
│   ┌─────────────────────────────────────────────────────────┐  │
│   │  Dumclaw npub: npub1xyz... (shared identity)           │  │
│   │                                                          │  │
│   │  • NostrClientTransport                                 │  │
│   │  • NostrSigner (signs with Dumclaw npub)                │  │
│   │  • Payment middleware (CEP-8)                           │  │
│   └─────────────────────────────────────────────────────────┘  │
│                               │                                 │
│                               │ Nostr events                    │
│                               ▼                                 │
│   CONTEXTVM RELAYS                                               │
│   ┌─────────────────────────────────────────────────────────┐  │
│   │  wss://relay.contextvm.org                               │  │
│   │  wss://relay2.contextvm.org                             │  │
│   │  wss://cvm.otherstuff.ai                                 │  │
│   └─────────────────────────────────────────────────────────┘  │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Payment Flow (CEP-8)

1. Dumclaw searches ContextVM marketplace
2. Server returns results with pricing
3. Dumclaw checks Cashu wallet balance
4. If sufficient: auto-pay Lightning invoice
5. If not: prompt user to fund wallet
6. Payment confirmed → receive workaround details
7. Store locally for future access

---

## Onboarding Wizard

```
┌─────────────────────────────────────────────────────────────────┐
│                                                                 │
│     ██████╗  ██████╗  ██████╗ ███╗   ███╗    ██╗███╗   ██╗  │
│     ██╔══██╗██╔════╝ ██╔═══██╗████╗ ████║   ███████║████╗ ███║ │
│     ██████╔╝██║  ███╗██║   ██║██╔████╔██║   ╚════██║██╔████╔██║│
│     ██╔═══╝ ██║   ██║██║   ██║██║╚██╔╝██║      ██╔╝██║╚██╔╝██║│
│     ██║     ╚██████╔╝╚██████╔╝██║ ╚═╝ ██║      ██║ ██║ ╚═╝ ██║│
│     ╚═╝      ╚═════╝  ╚═════╝ ╚═╝     ╚═╝      ╚═╝ ╚═╝     ╚═╝│
│                                                                 │
│                        v2.0 - Local AI Platform                  │
│                                                                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  STEP 1/7: Name your agent                                       │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │  Agent Name: [Gerald____________]                         │  │
│  └────────────────────────────────────────────────────────────┘  │
│                                                                 │
│  Your agent will be reachable at:                                │
│  @gerald.a1b2c3d4e5f6...                                         │
│                                                                 │
│                                                   [Next →]       │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### Configuration Options

| Step | Options | Default |
|------|---------|---------|
| 1. Name | Free text | Gerald |
| 2. Nostr | Generate new / Import existing | Generate |
| 3. Mode | Nostr+Web / Nostr only / Web only | Nostr+Web |
| 4. Relay | Standard / Advanced (strfry) | Standard |
| 5. Persona | Grumpy / Friendly / Custom | Grumpy |
| 6. Model | Auto-detect Ollama | Auto-detect |
| 7. Privacy | Enable shield / Cloud escalation | Shield on |

---

## File Structure

```
dumclaw/
├── src/dumclaw/
│   ├── __init__.py
│   ├── main.py                  # CLI entry point
│   │
│   ├── onboarding/
│   │   ├── wizard.py           # Interactive setup wizard
│   │   └── strfry.py          # Strfry configuration helper
│   │
│   ├── runtime/
│   │   ├── agent.py            # Main agent loop (Gerald)
│   │   ├── orchestrator.py     # Multi-call for small models
│   │   ├── tier.py             # Model detection & tier selection
│   │   ├── validator.py        # Tool/action validation
│   │   └── privacy.py          # Privacy shield implementation
│   │
│   ├── memory/
│   │   ├── database.py         # SQLite schema & queries
│   │   ├── embedding.py        # Ollama embedding client
│   │   ├── scheduler.py        # Embedding timing scheduler
│   │   ├── habit_learner.py   # Activity pattern learning
│   │   ├── vector_store.py     # Vector similarity search
│   │   └── export.py           # Backup/restore logic
│   │
│   ├── contextvm/
│   │   ├── client.py           # ContextVM SDK wrapper
│   │   ├── search.py           # Marketplace queries
│   │   ├── publish.py          # Publish workarounds
│   │   └── payment.py         # CEP-8 payment handling
│   │
│   ├── network/
│   │   ├── nostr.py           # Nostr client (NIP-17 gift wraps)
│   │   ├── listener.py         # Event intake
│   │   ├── publisher.py       # Event publishing
│   │   └── strfry.py         # Strfry integration
│   │
│   ├── llm/
│   │   ├── ollama.py          # Ollama client
│   │   └── cloud.py           # Cloud escalation (Pro)
│   │
│   ├── skills/
│   │   ├── registry.py        # Skill discovery & loading
│   │   ├── executor.py        # Skill execution
│   │   └── installer.py       # Skill installation
│   │
│   └── ui/
│       ├── web.py              # Web server (FastAPI)
│       └── templates/          # HTML templates
│
├── skills/                     # Bundled skills
│   ├── weather/
│   ├── contacts/
│   └── ...
│
├── data/                      # Runtime data
│   ├── memory.db              # Interactions, embeddings
│   ├── workarounds.db         # Snippets & solutions
│   └── dumclaw.db             # Agent identity, config
│
├── workspace/                 # Agent workspace
│
├── install.sh                 # curl | sh installer
├── docker-compose.yml
├── pyproject.toml
└── README.md
```

---

## Implementation Phases

### Phase 1: Foundation (Weeks 1-2) ✅ COMPLETE
- [x] Refactor config system (TOML)
- [x] Implement onboarding wizard
- [x] Model tier detection
- [x] Nostr key generation
- [x] Strfry configuration helper (advanced)

### Phase 2: Privacy Shield (Weeks 3-4) ✅ COMPLETE
- [x] Implement gift wrap handling (NIP-17)
- [x] Ensure user npub never exposed
- [x] Add output sanitization
- [x] Audit logging of identity leaks
- [x] Client-side filtering + relay-level (strfry) option

### Phase 3: Memory System (Weeks 5-6) ✅ COMPLETE
- [x] SQLite schema for interactions/embeddings
- [x] Ollama embedding integration (`llm/ollama.py`)
- [x] Embedding scheduler (idle-aware)
- [x] Habit learning
- [x] Export/import system

### Phase 4: Orchestration Engine (Weeks 7-8) ✅ COMPLETE
- [x] Small model orchestrator (`runtime/orchestrator.py`)
- [x] Intent parser with structured output (`runtime/intent_parser.py`)
- [x] Persona separation (`runtime/persona.py`)
- [x] Tool validator (`runtime/validator.py`)

### Phase 5: ContextVM Integration (Weeks 9-10) ✅ COMPLETE
- [x] ContextVM SDK wrapper (via CVMI CLI subprocess) (`contextvm/client.py`)
- [x] Marketplace search (`contextvm/search.py`)
- [x] CEP-8 payment handling (`contextvm/payment.py`)
- [x] Workaround publishing (`contextvm/publish.py`)
- [x] Cashu wallet integration (`contextvm/payment.py`)

### Phase 6: Skills v2 (Weeks 11-12) ✅ COMPLETE
- [x] Enhanced manifest schema (`skills/manifest.py`)
- [x] Skill discovery UI (SkillsExplorer)
- [x] CVMI explorer (`skills/explorer.py`)
- [x] One-click installer (`skills/installer.py`)

### Phase 7: Distribution (Weeks 13-14) ✅ COMPLETE
- [x] `curl | sh` installer (`install.sh`)
- [x] Docker Compose (`docker-compose.yml`, `Dockerfile`)
- [x] Documentation (`README.md`, `docs/`)
- [x] Demo skills (`skills/demo-hello/`)

---

## Technical Decisions

| Question | Decision | Rationale |
|----------|----------|-----------|
| **Config format** | TOML | Human-readable, structured |
| **Database** | SQLite | Proven, portable, single file |
| **Vector storage** | SQLite + custom | No external dependencies |
| **Web framework** | FastAPI | Modern, async, good docs |
| **ContextVM SDK** | CVMI CLI via subprocess | TypeScript SDK, Python not available |
| **Payments** | Cashu (mint) + NWC | Already in ContextVM ecosystem |
| **Relay filtering** | Client-side + optional strfry | Advanced users want relay-level |

---

## Open Questions

1. **ContextVM SDK language**: The SDK is TypeScript/JS. Should Dumclaw:
   - Call CVMI CLI via subprocess? (recommended)
   - Build a Node.js service as sidecar?
   - Wait for Python SDK?

2. **Cashu integration**: Should Dumclaw:
   - Bundle a Cashu mint (self-hosted)?
   - Connect to external mints only?
   - Support multiple mint strategies?

3. **Strfry requirement level**: Should strfry be:
   - Optional for all users?
   - Required for "advanced" mode only?
   - Recommended in docs but not UI?

4. **Minimum viable features for v2.0**:
   - Core: Onboarding + Privacy Shield + Local skills
   - v2.0: Add Memory + Multi-call orchestration
   - v2.1: Add ContextVM integration
   - v2.2: Add payments + marketplace

5. **Device migration**: Should Dumclaw support:
   - Full backup/restore? (recommended)
   - Incremental sync via Nostr events?
   - Both?

---

## References

- [ContextVM SDK](https://github.com/ContextVM/sdk)
- [ContextVM Documentation](https://docs.contextvm.org)
- [CVMI CLI](https://github.com/ContextVM/cvmi)
- [Awesome ContextVM](https://github.com/ContextVM/awesome)
- [CEP-8 Payments](https://docs.contextvm.org/spec/ceps/cep-8/)
- [Strfry Relay](https://github.com/hoytech/strfry)
- [Why Strfry Filtering](./docs/why_strfry.md)
