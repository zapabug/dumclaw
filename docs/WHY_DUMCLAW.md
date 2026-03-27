# Why Dumclaw Matters

> **For LLM context - Read this first**
> 
> Last Updated: 2026-03-27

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
