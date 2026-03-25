# Why Dumclaw Matters

> **For LLM context - Read this first**
> 
> Last Updated: 2026-03-25

---

## The Problem

Current AI systems waste massive context on simple tasks:

```
User says: "hello"

Other AI sees:
- System prompt (5k tokens)
- Conversation history (10k tokens)
- Memory embeddings
- Skill schemas
- User message
─────────────────────────────
Total: ~17,000 tokens

Dumclaw sees:
- System: "Route to skill, format response" (100 tokens)
- User message
─────────────────────────────
Total: ~100 tokens

Result: 170x less context for the same task
```

---

## What Dumclaw Is

A local-first AI agent platform where:

1. **Python does the work** - LLM just routes and formats
2. **LLM is dumb and fast** - Tiny context, specific calls
3. **Skills execute locally** - No cloud needed for most tasks
4. **Privacy by default** - Cloud sees clean queries, never patterns

---

## The Three Tiers

### CORE (Always)
- **LOCAL LLM BY DEFAULT** - cloud optional, not recommended
- OpenAI-compatible API
- Supported local providers: **llama.cpp, vllm, Ollama**
- Privacy shield ALWAYS ON
- Embedding model for pattern stripping

### AGENT
- Local mid-range LLM (7B+)
- Semi-autonomous reasoning
- Encrypted memories - cloud NEVER accesses
- Cloud optional, not recommended

### PRO (Smart Proxy)
- Tiny LLM works (1B)
- Extracts intent → reformats → submits to cloud
- Cloud sees clean queries, no patterns, no fingerprints
- Privacy shield strips everything before cloud

---

## Key Principles

### 1. Context Minimization
- LLM never sees full skill manifests
- Only: skill name + extracted params + result
- Each LLM call: 50-100 tokens max

### 2. Python Does Work
```
User: "dm alice hey"

LLM 1: Intent → skill="dm", recipient="alice"
TOOL: Python sends DM
LLM 2: Format → "done"
```
LLM never touches contacts, never sends DMs.

### 3. Multi-Call Pipeline
Simple tasks: 2 LLM calls (intent + format)
Complex tasks: More calls, but each is tiny

### 4. LLM Babysitting
"AI is good but limited"
- Validate routing decisions
- Fallback to keyword matching
- User can correct and system learns

---

## Privacy Shield

Three layers protect user identity:

```
Layer 1: Nostr (NIP-17 Gift Wrap)
  → WHO talks to Dumclaw is hidden

Layer 2: Local LLM
  → Strips behavioral patterns
  → Compresses to minimal prompt

Layer 3: Cloud (if used)
  → Sees only clean, anonymous queries
  → No typos, no timing, no fingerprints
```

---

## Memory Security

```
CLOUD CAN ACCESS:
✓ Skill manifests (read-only, for installation)
✓ Skill schemas
✓ How skills work

CLOUD CANNOT ACCESS:
✗ Encrypted memories
✗ Conversation history
✗ Behavioral patterns
✗ User identity
```

Memory stays encrypted locally. Even when cloud helps install skills, raw memory data NEVER leaves the device.

---

## Skill Names = User Triggers

Skill names match how users naturally invoke them:

| User Says | Skill Name | What Happens |
|-----------|------------|--------------|
| "post" or "note" | `public_post` | Publish to Nostr |
| "dm alice" | `dm` | Send direct message |
| "weather" | `weather` | Get weather |
| "schedule" | `cron` | Schedule reminder |

Trigger matching: The 1B model doesn't parse deeply, just matches keywords.

---

## Skill Routing Flow

```
User: "post hello world to nostr"

┌─────────────────────────────────────────────┐
│ LLM 1: Intent + Route (~50 tokens)         │
│ Output: skill="public_post", content="..." │
└─────────────────────────────────────────────┘
                    │
                    ▼
┌─────────────────────────────────────────────┐
│ Python Skill (public_post)                  │
│ - Executes: posts to relay                  │
│ - Returns: reply_hint="posted successfully" │
└─────────────────────────────────────────────┘
                    │
                    ▼
┌─────────────────────────────────────────────┐
│ LLM 2: Format Response (~30 tokens)        │
│ Output: "Done. Posted to nostr."            │
└─────────────────────────────────────────────┘
```

**Total: 2 LLM calls, ~80 tokens, just reasoning time**

---

## Skill Wrapper Framework

The SkillWrapper is THE framework for admin-level cloud execution:

```
┌─────────────────────────────────────────────────────────────────────┐
│              SKILL WRAPPER: WHAT TINY LLM NEEDS                      │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  SETUP FLOW:                                                        │
│                                                                      │
│  1. User sets up Dumclaw                                           │
│                                                                      │
│  2. Dumclaw asks: "What's your npub?"                              │
│     User submits → stored as admin npub                             │
│                                                                      │
│  3. Dumclaw asks: "Should I fetch your contacts for DMs?"         │
│     If yes → contacts skill pulls from Nostr                        │
│     If no → dm skill needs manual contact entry                     │
│                                                                      │
│  4. For each skill:                                               │
│     • What does it need to work?                                   │
│     • User grants permissions                                      │
│     • Skill wrapper stores requirements                              │
│                                                                      │
│  ─────────────────────────────────────────────────────────────────  │
│                                                                      │
│  AT RUNTIME:                                                        │
│                                                                      │
│  Task: "dm alice hey"                                             │
│                                                                      │
│  Skill wrapper checks:                                              │
│  • Do I have alice's npub?                                         │
│  • If no → ask user OR try contacts skill                          │
│  • If yes → execute                                                │
│                                                                      │
│  Tiny LLM never needs to know:                                     │
│  • How to find contacts                                            │
│  • How to lookup npubs                                             │
│  • What permissions are granted                                     │
│                                                                      │
│  Wrapper handles:                                                   │
│  • Skill prerequisites                                             │
│  • Permission checks                                               │
│  • Missing data requests                                           │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### Permission Types

| Permission | What It Allows |
|------------|----------------|
| CONTACTS | Access to contact list |
| NOSTR | Nostr relay access |
| PHONE | Phone/SMS access |
| CLOUD | Cloud LLM access |
| MEMORY | Dumclaw memory access |
| WALLET | Ecash/wallet access |

---

## Evolution Path

```
DUM MODE (Minimal)
  ↓ (better hardware)
AGENT MODE (local 7B+)
  ↓ (add cloud)
PRO MODE (privacy shield + tiny LLM + cloud)
```

Same Dumclaw core, evolves with time and compute.

---

## Why Not Just Use Cloud AI?

1. **Context waste** - 17k tokens for "hello"
2. **Cost** - Every token costs money
3. **Privacy** - Cloud sees everything about you
4. **Speed** - Large context = slow inference
5. **Sovereignty** - You don't own the model

---

## Summary

Dumclaw = **LOCAL BY DEFAULT**, cloud optional (not recommended)

- Python does work, LLM just routes
- Each LLM call: 50-100 tokens
- Local LLM providers: llama.cpp, vllm, Ollama (OpenAI-compatible)
- Privacy shield: Cloud stays dumb
- Encrypted memories: Never shared
- Skills: User triggers, local execution

**The 17k context problem is solved.**
