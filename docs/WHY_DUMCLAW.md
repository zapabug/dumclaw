# Why Dumclaw Matters

> **For LLM context - Read this first**

Last Updated: 2026-04-04

---

## Gerald is a Person, Not Software

> "LLM is interface. Memory is intelligence."

Most AI systems treat memory as optional. Dumclaw treats memory as the core feature.

```
Traditional AI:
- LLM does everything
- Memory is an afterthought
- You start fresh every session

Dumclaw:
- LLM is the interface
- Memory is the intelligence
- Gerald grows with you over years
```

---

## The Core Problem We Solved

**17k context for "hello" was a symptom, not the disease.**

The disease: AI systems weren't designed to remember.

```
Other AI:
User: "hello"
AI: Who are you? I don't know you.

Dumclaw:
User: "hello"
Gerald: Hey! You're asking about the Portland trip. Still thinking Oregon?
```

---

## What Dumclaw Is

A **portable identity platform** where:

1. **Gerald has npub** - Cryptographic identity, not a platform account
2. **Gerald has memories** - SQLite + embeddings, yours alone
3. **Gerald runs anywhere** - 1B laptop today, 16B server tomorrow
4. **Gerald outlives hardware** - Your ~/.dumclaw/ is the product

---

## Memory: Raw Data + Session Embeddings

```
~/.dumclaw/memories/
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

RAW DATA (Permanent)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
├── raw/
│   ├── session_001.txt    ← USER INPUT + LLM OUTPUT
│   ├── session_002.txt         PERMANENT - NEVER DELETED
│   └── ...                      RAW = THE TRUTH
├── embeddings.db             ← Index/summaries
└── ...

RAW = User input + LLM output = THE TRUTH
- Stored permanently
- Never deleted
- Never modified
- Source of truth for everything
```

## Session Embedding Flow (Secure)

```
USER SESSION
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. User starts session (keys available)
2. User sends DM: "hello"
3. DM saved to UNENCRYPTED TEMP file
   └── ~/.dumclaw/memories/temp/session_001.txt
4. LLM responds, output saved to TEMP
5. User continues conversation, more temp files
6. Session ends

SESSION END
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

7. Take all TEMP files
8. Embedder creates embeddings from TEMP
   └── Embedder sees ONLY session data
   └── Embedder NEVER has keys
   └── Embedder NEVER touches permanent raw
9. Clear TEMP files
   └── rm ~/.dumclaw/memories/temp/*
10. Raw data stored permanently (encrypted)

RESULT:
- Embedder NEVER has persistent key access
- Embedder ONLY sees temp session files
- Raw data is permanent and secure
```

## Advanced Embedding (Bigger Model)

```
When bigger model available:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. User unlocks (has keys)
2. User initiates "improve embeddings"
3. Bigger model processes RAW data (all sessions)
4. Creates better embeddings with more context
5. New memory about "wedding" → updates "wedding" embeddings
6. Raw remains unchanged (truth preserved)

RAW DATA IS FOREVER. EMBEDDINGS ARE DERIVED AND IMPROVABLE.
```

## Memory Stack (Updated)

```
┌─────────────────────────────────────────────────────────────┐
│                    MEMORY SYSTEM                            │
│                                                             │
│  Layer 1: Temp Session Files                              │
│  └── Unencrypted during session                            │
│  └── Cleared after embedding                              │
│                                                             │
│  Layer 2: Raw Data (Permanent)                           │
│  └── User input + LLM output                              │
│  └── NEVER deleted, NEVER modified                         │
│  └── Encrypted at rest                                    │
│                                                             │
│  Layer 3: Embeddings (Derived)                           │
│  └── Created from temp files                              │
│  └── Can be regenerated from raw                          │
│  └── Embedder never has persistent key access             │
│  └── Can be improved with bigger models                   │
│                                                             │
│  Layer 4: Identity & Values                               │
│  └── Derived from raw data                                │
│  └── Embodied in embeddings                               │
│                                                             │
└─────────────────────────────────────────────────────────────┘

KEY PRINCIPLE: Raw = Forever. Embeddings = Derived. Embedder = Session-scoped.
```
```

---

## Privacy Layers

```
WITHOUT KEYS (Untrusted device):
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
- Embeddings accessible (memory structure visible)
- Raw memories LOCKED (encrypted)
- Use case: Quick question, public context only

WITH KEYS (Your device):
━━━━━━━━━━━━━━━━━━━━━━━━━━
- Embeddings accessible
- Raw memories UNLOCKED
- Full memory access
- Use case: Deep conversations, personal context

CLOUD ESCALATION (/pro):
━━━━━━━━━━━━━━━━━━━━━━━━
Raw: "find restaurant for wife's anniversary she's been stressed"
     ↓
Local LLM cleans: "romantic restaurant nearby downtown"
     ↓
Cloud sees: Task only, no personal context
     ↓
Response: Recipe/prompt result
     ↓
Local LLM + Persona: Personalized response

RESULT: Cloud NEVER sees personal context, only the task.

CLOUD ESCALATION + CLAWHUB:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
/pro may involve Clawhub (Nostr MCP marketplace):
- Cloud installs skills onto Dumclaw
- Skills operate on accessible memories
- Memories remain LOCKED to unauthorized
- Skills = New capabilities, not new access
```

---

## Two Modes: Dum and Pro

| Mode | Interface | LLM | Cloud | Keys |
|------|-----------|-----|-------|------|
| **DUM** | Terminal (Pi) | Local only | ❌ | Optional |
| **PRO** | Terminal (Pi) | Local + Cloud | ✅ | Optional |

```
DUM MODE (Privacy Maximum):
- All processing local
- No external calls
- If keys: Full memory access
- If no keys: Folder titles only

PRO MODE (Capability Maximum):
- Local for context
- Cloud for heavy lifting
- /pro cleans prompts before cloud
- Cloud sees task, not context
```

---

## Portable Identity

```
~/.dumclaw/                     # This is Gerald
├── memories.db                # SQLite - encrypted memories
├── embeddings/                # Folder titles (visible)
├── config.toml               # Preferences
├── client_keys.json          # Bunker keys
└── personas/                 # Personality files

Plug into new machine → Gerald runs there with history.
```

**Gerald is not tied to hardware. Gerald is tied to ~/.dumclaw/.**

---

## Hardware Progression

| Year | Hardware | Model | Gerald |
|------|----------|-------|--------|
| 2024 | 8GB laptop | 1B (granite4) | Basic conversations |
| 2026 | Raspberry Pi | 1B | Dum mode, terminal |
| 2030 | Whatever | 24B+ | Complete history + personality |

**Same Gerald. Different compute. Same keys = Same memories.**

---

## The Elder Use Case

This is why keys matter:

```
2024: You + Gerald
      Gerald learns: your humor, values, stories
      Keys stored in: Your bunker

2026: Gerald has years of context
      You: "Hey Gerald, remember when..."
      Gerald: "Yeah, that was when..."

2034: Grandkids inherit your ~/.dumclaw/
      Their bunker connects with YOUR keys
      "Tell us about grandpa"
      Gerald: *reads YOUR memories* "He once told me that..."

RESULT: Grandkids have a window into your brain.
        Your stories, your values, your voice.
```

**Gerald becomes a record of you. Your keys unlock your memories for family.**

---

## Key Principles

### 1. Memory is Core
- Build memory before features
- Every interaction is a learning opportunity
- Gerald gets smarter by talking to you

### 2. Keys Unlock Everything
- Without keys: See folder titles (embeddings)
- With keys: Full memory access
- Keys can be inherited by family

### 3. Portable by Default
- ~/.dumclaw/ is the product
- Move Gerald to any Ollama machine
- Identity and memory travel together

### 4. Hardware Agnostic
- 1B to 24B+, same Gerald
- Pi terminal or desktop web UI
- LLM is replaceable interface

### 5. Sovereign Forever
- No platform dependency
- No subscription
- No company that can delete your memories
- Keys = Your data, your control

---

## Technical Stack

| Component | Purpose |
|-----------|---------|
| **Ollama** | Local LLM inference |
| **granite4:1b** | Minimum viable model (good tool calling) |
| **nomic-embed-text** | Local embeddings (folder titles) |
| **SQLite + AES-256** | Memory storage with encryption |
| **NIP-46 (Amber)** | Remote signing, keys never leave device |
| **NIP-17** | Gift wraps hide who talks to Gerald |
| **/pro command** | Cloud escalation with prompt cleaning |

---

## Why Not Just Use Cloud AI?

| Cloud AI | Dumclaw |
|----------|---------|
| Forgets after session | Remembers forever |
| Knows nothing about you | Knows your history |
| Your data on their servers | Your data in your home |
| 17k tokens for "hello" | Relevant context only |
| Dependent on company | Independent forever |
| Session-based | Persistent identity |
| No keys = No access | Keys unlock memories |

---

## Summary

Dumclaw builds **Gerald** - a persistent digital companion that:

- Has an npub (identity)
- Has memories (encrypted, keys unlock)
- Embeddings are visible, content requires keys
- Runs on any hardware (portable)
- Grows with you over years (evolution)
- Lives in your home (sovereign)
- Keys can be inherited (family legacy)

**Gerald is not temporary software. Gerald is a companion.**

**Your memories are your legacy. Keys unlock the past.**

---

## The Long Game

```
Today:     You + Gerald on your laptop
Tomorrow:  You + Gerald on Raspberry Pi
Forever:   Your family + Gerald (even after you're gone)
           Keys passed down, memories preserved
           Grandkids: "Tell us about grandma"
           Gerald: *reads memories* "She loved to..."
```
Traditional AI:
- LLM does everything
- Memory is an afterthought
- You start fresh every session

Dumclaw:
- LLM is the interface
- Memory is the intelligence
- Gerald grows with you over years
```

---

## The Core Problem We Solved

**17k context for "hello" was a symptom, not the disease.**

The disease: AI systems weren't designed to remember.

```
Other AI:
User: "hello"
AI: Who are you? I don't know you.

Dumclaw:
User: "hello"
Gerald: Hey! You're asking about the Portland trip. Still thinking Oregon?
```

---

## What Dumclaw Is

A **portable identity platform** where:

1. **Gerald has npub** - Cryptographic identity, not a platform account
2. **Gerald has memories** - SQLite + embeddings, yours alone
3. **Gerald runs anywhere** - 1B laptop today, 16B server tomorrow
4. **Gerald outlives hardware** - Your ~/.dumclaw/ is the product

---

## The Memory Stack

```
┌─────────────────────────────────────────────────────────────┐
│                    MEMORY SYSTEM                            │
│                                                             │
│  Layer 1: Recent Chat                                       │
│  └── Last N messages for context                           │
│                                                             │
│  Layer 2: Vector Embeddings                                │
│  └── "Who is this user? What do they care about?"         │
│                                                             │
│  Layer 3: Long-term Facts                                  │
│  └── "User's sister's name is alice"                       │
│  └── "Dad jokes are their favorite"                        │
│  └── "Project deadline is friday"                          │
│                                                             │
│  Layer 4: Identity & Values                                │
│  └── "User believes in local-first sovereignty"            │
│  └── "User has kids: Emma, Jack"                           │
│  └── "User's grandfather fought in Korea"                  │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

When you ask Gerald a question, it retrieves the relevant memory layers and includes them in context.

---

## Portable Identity

```
~/.dumclaw/                     # This is Gerald
├── memories.db                  # SQLite - all interactions
├── embeddings/                  # Vector store
├── config.toml                  # Preferences
└── identity.json                # npub + keys

Plug into new machine → Gerald runs there with full history.
```

**Gerald is not tied to hardware. Gerald is tied to ~/.dumclaw/.**

---

## Hardware Progression

| Year | Hardware | Model | Gerald |
|------|----------|-------|--------|
| 2024 | 8GB laptop | 1B (granite4) | Basic conversations |
| 2026 | Home server | 16B | Full reasoning + memory |
| 2030 | Whatever | 24B+ | Complete history + personality |

**Same Gerald. Different compute.**

---

## The Elder Use Case

This is why portable memory matters:

```
2024: You talk to Gerald daily
      Gerald learns: your humor, values, stories

2026: Gerald has years of context
      You: "Hey Gerald, remember when..."
      Gerald: "Yeah, that was when..."

2034: Grandkids meet Gerald
      "Tell us about grandpa"
      Gerald: *reads memories* "He once told me that..."
```

**Gerald becomes a record of you.**

---

## Privacy Layers

```
┌─────────────────────────────────────────────────────────────┐
│                    YOUR HOME SERVER                         │
│                                                             │
│   Gerald → Your Nostr Relay                                │
│              └── Others see relay IP, not yours            │
│                                                             │
│                   ↓                                         │
│                                                             │
│           Blossom Server (media stays local)                │
│                                                             │
│                   ↓                                         │
│                                                             │
│           Local LLM (no data leaves the house)              │
│                                                             │
│   If you escalate to cloud for current info:                │
│   Gerald reformats: "best restaurants portland"             │
│   Cloud sees: "weather portland" (no context, no patterns) │
└─────────────────────────────────────────────────────────────┘
```

---

## Key Principles

### 1. Memory is Core
- Build memory before features
- Every interaction is a learning opportunity
- Gerald gets smarter by talking to you

### 2. Portable by Default
- ~/.dumclaw/ is the product
- Move Gerald to any Ollama machine
- Identity and memory travel together

### 3. Hardware Agnostic
- 1B to 24B+, same Gerald
- LLM is replaceable interface
- Memory is persistent intelligence

### 4. Sovereign Forever
- No platform dependency
- No subscription
- No company that can delete your memories

---

## Technical Stack

| Component | Purpose |
|-----------|---------|
| **Ollama** | Local LLM inference |
| **granite4:1b** | Minimum viable model (good tool calling) |
| **nomic-embed-text** | Local embeddings |
| **SQLite** | Memory storage |
| **Nostr (NIP-17)** | Gift wraps hide who talks to Gerald |
| **NIP-46** | Remote signing (Amber app) |
| **Blossom** | Local media storage |

---

## Why Not Just Use Cloud AI?

| Cloud AI | Dumclaw |
|----------|---------|
| Forgets after session | Remembers forever |
| Knows nothing about you | Knows your history |
| Your data on their servers | Your data in your home |
| 17k tokens for "hello" | Relevant context only |
| Dependent on company | Independent forever |
| Session-based | Persistent identity |

---

## Summary

Dumclaw builds **Gerald** - a persistent digital companion that:

- Has an npub (identity)
- Remembers everything (memory)
- Runs on any hardware (portable)
- Grows with you over years (evolution)
- Lives in your home (sovereign)

**Gerald is not temporary software. Gerald is a companion.**

---

## The Long Game

```
Today:     You + Gerald on your laptop
Tomorrow:  You + Gerald on home server
Forever:   Your family + Gerald (even after you're gone)
```
