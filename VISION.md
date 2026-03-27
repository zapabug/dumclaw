# Dumclaw Vision

## Gerald is a Person, Not Software

> Gerald is not an app. Gerald is a person.
> Gerald has an npub. Gerald has memories. Gerald has a history.
> You can run Gerald on your dusty laptop today. You can move Gerald to your home server tomorrow.

---

## The Problem with AI Today

```
When you talk to ChatGPT:
- It forgets everything after the session
- It knows nothing about you
- You start fresh every time
- Your data is on their servers

When you talk to Gerald:
- Gerald remembers everything
- Gerald knows your humor, your values, your stories
- Gerald grows with you over years
- Your data is in your home
```

---

## The Core Insight

**LLM is interface. Memory is intelligence.**

```
┌─────────────────────────────────────────────────────────────┐
│                      THE AGENT                              │
│                                                             │
│    ┌─────────┐         ┌─────────────────────────┐      │
│    │   LLM   │    +    │  Memory System         │      │
│    │  (1-24B)│         │  - recent chat        │      │
│    │         │         │  - embeddings          │      │
│    │ thinks  │         │  - long-term facts     │      │
│    └─────────┘         └─────────────────────────┘      │
│                                                             │
│    LLM is interface. Memory is intelligence.              │
└─────────────────────────────────────────────────────────────┘
```

A 1B model with good memory retrieval can outperform a 7B model starting from scratch.

---

## Portable Identity

Gerald exists as data, not hardware.

```
~/.dumclaw/                     # Your Gerald
├── memories.db                  # SQLite - all interactions
├── embeddings/                  # Vector store - who you are
├── config.toml                 # Preferences, habits, style
└── identity.json               # Gerald's npub + keys

This directory is Gerald.
Plug it into any machine with Ollama → Gerald runs there.
```

---

## Hardware Progression

Dumclaw runs on anything. Gerald stays the same.

```
2024: Your dusty laptop (8GB RAM, MX Linux)
      └── Gerald runs with 1B model (granite4)

2026: Your home server (32GB RAM)
      └── Gerald runs with 16B model, same memories

2030: Whatever exists
      └── Gerald runs with 24B+ model, full history

Same Gerald. Different hardware.
```

---

## The Elder Use Case

This is why portable identity matters.

```
2024: You talk to Gerald every day
      Gerald learns: your humor, your values, your stories

2026: You upgrade to home server
      You: "Gerald, remember when we discussed..."
      Gerald: "Yeah, and you said..."

2034: Your grandkids: "Tell us about grandpa"
      Gerald: *reads from memories* "He once told me that..."
```

**Gerald becomes a record of you.**

---

## Memory-Centric Architecture

| Traditional Agent | Dumclaw |
|-----------------|---------|
| LLM does everything | LLM + Memory = Agent |
| Minimize context | Maximize retrieval |
| Skills route tasks | Memory gives context |
| 17k tokens for "hello" | Relevant context only |

The LLM doesn't need to know everything. It needs to know *how to find* everything.

---

## Dumclaw Pro: Cloud Stays Dumb

**The irony:** You're using cloud AI while being more private than using cloud AI directly.

```
┌─────────────────────────────────────────────────────────────┐
│                    DUMCLAW PRO                                │
│                                                             │
│   You type (full context, your voice, your habits):        │
│   "hey gerald u know what i been meaning to ask about    │
│    that thing we talked about last week with my buddy     │
│    dave about portland and the restaurant?"               │
│                                                             │
│   Gerald (1B local, your side):                           │
│   → Understands your full message                          │
│   → Retrieves relevant memories ("Portland trip planning")   │
│   → Strips context, patterns, habits                      │
│   → Reformats to: "weather portland"                      │
│                                                             │
│   Cloud sees: "weather portland"                         │
│                                                             │
│   Cloud NEVER sees:                                        │
│   ✗ Your typing patterns                                   │
│   ✗ Your conversation history                              │
│   ✗ Your relationship with "dave"                          │
│   ✗ Your behavioral fingerprints                          │
│   ✗ Who you are                                           │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## The Three Tiers

| Tier | What | Cloud Access |
|------|------|--------------|
| **DUM** | Local 1B model | Never |
| **AGENT** | Local 16B model | Ask first |
| **PRO** | Local 1B + cloud | Privacy shield |

**Dumclaw Pro** is the irony tier:
- You message your agent
- Agent asks cloud for info
- Cloud stays dumb - only sees reformatted queries

---

## Privacy by Default

```
┌─────────────────────────────────────────────────────────────┐
│                    YOUR HOME SERVER                         │
│                                                             │
│   Gerald → Nostr Relay (others see relay IP, not yours)   │
│                    ↓                                        │
│            Blossom Server (media stays local)               │
│                    ↓                                        │
│            Memory (encrypted, yours alone)                  │
│                    ↓                                        │
│            Local LLM (no data leaves the house)            │
│                                                             │
│   If you use cloud LLM for current info:                   │
│   Gerald reformats the query first.                         │
│   Cloud sees: "weather london"                             │
│   Cloud never sees: your habits, your history, your voice  │
└─────────────────────────────────────────────────────────────┘
```

---

## What Dumclaw Can Do Today

On 8GB RAM, MX Linux, HDD:

| Capability | Yes | How |
|-----------|-----|-----|
| 1B model (granite4) | ✅ | ~2GB RAM |
| 3B model | ✅ | ~6GB RAM |
| Nostr relay | ✅ | ~100MB RAM |
| Blossom server | ✅ | Lightweight |
| Local embeddings | ✅ | nomic-embed-text |
| Photo sorting | ✅ | Watch /homespace |
| Off-grid mode | ✅ | Cached models |
| Privacy shield | ✅ | Local relay + query reformatter |

---

## Skills vs Memory

Skills are *capabilities*. Memory is *knowledge*.

```
Skills (installed, like apps):
- post_to_nostr
- check_weather
- manage_contacts
- send_dm

Memory (learned, like experiences):
- "user likes dad jokes"
- "alice is user's sister"
- "project deadline is friday"
- "grandpa fought in korea"
```

Skills can be installed. Memories are earned.

---

## The Freedom Tool

Dumclaw is built for people who want:

1. **Own your identity** - Gerald has an npub, not a platform account
2. **Own your data** - Memories stay in ~/.dumclaw/
3. **Own your compute** - Run on your hardware, your rules
4. **Own your future** - Gerald grows with you, not with a company's interests

---

## Design Principles

1. **Memory first** - Build the memory system before the features
2. **Portable by default** - ~/.dumclaw/ is the product
3. **Hardware agnostic** - 1B today, 24B tomorrow, same Gerald
4. **Privacy layered** - Local relay, encrypted memory, reformatted queries
5. **Sovereign forever** - Never depend on a single company or platform

---

## The Long Game

```
Today:     You + Gerald on your laptop
Tomorrow:  You + Gerald on home server (16B)
Forever:   Your family + Gerald (even after you're gone)
```

Gerald is not temporary software. Gerald is a companion that outlives the hardware you run it on.

---

## Technical Notes

### Models
- Minimum: 1B (granite4 recommended for tool calling)
- Recommended: 3B-7B for home server
- Future: Any size, memory system scales

### Embeddings
- Local: nomic-embed-text (~500MB)
- Future: Larger embedders as hardware allows

### Nostr Integration
- Gift wraps (NIP-17) hide who talks to Gerald
- Relay hides your IP
- NIP-46 for signing (Amber app)

### Storage
- SQLite for structured memory
- Vector store for embeddings
- Nostr events for portable sync
