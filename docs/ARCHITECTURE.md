# Dumclaw Architecture Document

> **Version:** 2.2  
> **Last Updated:** 2026-03-25  
> **Status:** ARCHITECTURAL DESIGN COMPLETE

---

## Overview

Dumclaw is a local-first Nostr-native AI agent platform designed for old devices (1-3B models). It prioritizes privacy, sovereignty, and interoperability with the broader "claw" ecosystem.

**Core Philosophy**: Build infrastructure for action first. Intelligence can improve later.

---

## Three-Tier Runtime

| Tier | Name | Model | Skills | Cloud | LLM Handling |
|------|------|-------|--------|-------|-------------|
| **T0** | Dumclaw Minimal | 500M-1B | Core (direct execute) | Never | Good but limited - babysit |
| **T1** | Dumclaw (Agent) | ~20B ideal / 9B limited | 3-5 semi-auto | Request permission | Good but limited - babysit |
| **T2** | Dumclaw Pro | Any | Unlimited | Privacy shield | Good but limited - babysit |

### Tier Definitions

**Core Principle**: The AI is good but limited. We must account for and babysit the local LLM.

#### T0: Dumclaw Minimal

- **Hardware**: Any device (Pi, old laptop, etc.)
- **Model**: 500M-1B parameters
- **LLM Role**: Communicator only - formats skill output into human language
- **Skills**: Core skills that execute directly (LLM doesn't do the work)
- **Cloud**: Never
- **LLM Babysitting**: Simple keyword triggers, robust fallback, user correction
- **Example**: "schedule 3pm meeting" → cron skill executes → LLM says "Done"

#### T1: Dumclaw (Agent)

- **Hardware**: ~20B model ideally, **9B with limited skills** as alternative
- **Model**: 9B-20B+ parameters
- **LLM Role**: Reasoning and orchestration (with validation)
- **Skills**: 3-5 skills with semi-autonomous execution (limited set)
- **Cloud**: Can request permission from user for specific tasks
- **LLM Babysitting**: Validate all LLM output, conservative routing, error recovery
- **Example**: Complex multi-step tasks that require reasoning

#### T2: Dumclaw Pro

- **Hardware**: Any capable device
- **Model**: Any (local inference)
- **LLM Role**: Local reasoning + cloud escalation for knowledge gaps
- **Skills**: Unlimited
- **Cloud**: Automatic via privacy shield when model knowledge is stale
- **LLM Babysitting**: Privacy shield + cloud validation for knowledge gaps
- **Example**: "What's in the news today?" → detects knowledge gap → cloud for current info

---

## Skill Architecture

### Skill Manifest Schema

Skills use a universal manifest format compatible with all "claw" agents. **Skill names are trigger-based** - they match what users naturally say, not internal implementation:

```json
{
  "name": "public_post",
  "version": "1.0.0",
  "source": "clawhub|cvmi|local",
  "author": "npub1...or-name",
  
  "capabilities": {
    "tier": "minimal|agent|pro",
    "min_model": "500m|1b|3b|7b",
    "execution": "llm_only|direct_execute|hybrid",
    "tools_required": ["python3", "curl"]
  },
  
  "actions": {
    "post": {
      "description": "Publish a public note to Nostr",
      "parameters": {...},
      "returns": "..."
    }
  },
  
  "triggers": ["post", "note", "publish", "send to relays"],
  
  "max_skill_slot_cost": 1
}
```

### Skill Name = User Trigger

Skill names MUST match how users naturally invoke them:

| User Says | Skill Name | Action |
|-----------|------------|--------|
| "post" or "note" | `public_post` | Publish to Nostr |
| "send message" or "dm alice" | `dm` | Send direct message |
| "weather" or "forecast" | `weather` | Get weather info |
| "schedule" or "remind me" | `cron` | Schedule reminders |
| "search" or "find" | `search` | Search the web |

### Skill Capability Levels

| Level | Tier | Model | Execution Mode |
|-------|------|-------|----------------|
| S0 | Minimal | 500M | Direct execute only |
| S1 | Minimal | 1B | Direct + simple routing |
| S2 | Agent | 9B | Limited skills, semi-auto |
| S3 | Agent | ~20B | Full agent capabilities |
| S4 | Pro | Any | Cloud-capable |

### Skill Router (Normal Mode)

The local LLM routes intents to skills using **intent + expression matching**:

```python
class SkillRouter:
    MAX_SKILLS = 6  # Slots available in normal mode
    
    def route(self, message: str) -> Optional[Tuple[Skill, dict]]:
        """
        Route user message to skill using intent + expression matching.
        
        Process:
        1. Local LLM extracts intent + key expressions
        2. Match against skill triggers
        3. Fallback to keyword matching if LLM fails
        
        Example:
        "hey post this to nostr" → intent: publish, expr: ["post", "nostr"] → public_post
        "dm alice hey whats up" → intent: send_message, expr: ["dm", "alice"] → dm
        """
        pass
    
    def list_active(self) -> List[Skill]:
        """Return active skills for current tier."""
        pass
```

**Because local LLM is limited, the router must be robust**:
- Intent extraction may be imperfect → fallback to keyword matching
- User can correct routing → learning improves over time
- System validates before execution → catches LLM mistakes
- **Babysitting the LLM**: assume AI is good but limited, always verify

### LLM Babysitting Principles

Since Dumclaw assumes local LLM is **good but limited**:

1. **Validate before execute**: Never execute LLM output without validation
2. **Fallback chain**: LLM → keyword match → explicit prompt → reject
3. **User correction**: When LLM is wrong, user corrects and system learns
4. **Conservative routing**: If uncertain, ask user to confirm
5. **Error recovery**: When LLM fails, graceful degradation to simpler matching

### Intent + Expression Matching

| User Message | Intent | Key Expressions | Skill Matched |
|-------------|--------|----------------|---------------|
| "post this to nostr" | publish | post, nostr | public_post |
| "dm alice hey" | send_message | dm, alice | dm |
| "tell alice i said hi" | send_message | tell, alice | dm |
| "weather in lisbon" | get_weather | weather, lisbon | weather |
| "forecast for this week" | get_forecast | forecast, week | weather |
| "schedule 3pm meeting" | schedule | schedule, 3pm | cron |

### Admin Skills (Admin Mode)

Triggered by `*admin*` command:

| Skill | Purpose |
|-------|---------|
| `skill_installer` | Install from ClawHub, CVMI, or any claw source |
| `cloud_helper` | Delegate complex tasks to cloud LLM |
| `system_config` | Configure Dumclaw settings |

---

## Privacy Shield Architecture

The three-layer privacy model:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         PRIVACY SHIELD ARCHITECTURE                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Layer 1: NOSTR (NIP-17 Gift Wrap)                                          │
│  ─────────────────────────────────────────────────                          │
│  • WHO is talking to Dumclaw is hidden                                      │
│  • Ephemeral keys, encrypted content                                        │
│  • User's npub NEVER leaves device                                         │
│                                                                              │
│  Layer 2: GERALD (Local LLM)                                               │
│  ─────────────────────────────────────────────────                          │
│  • Hides HOW user communicates                                             │
│  • Strips behavioral fingerprint                                            │
│  • Compresses to minimal token cost                                         │
│  • Normal user "what's the weather in lisbon please" → "weather lisbon"    │
│                                                                              │
│  Layer 3: CLOUD API (if needed)                                            │
│  ─────────────────────────────────────────────────                          │
│  • Sees only clean, structured queries                                      │
│  • No typos, timing, device fingerprint                                     │
│  • No conversation history                                                  │
│  • No user identity                                                         │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### What Cloud Sees

| User Said | Cloud Receives |
|-----------|----------------|
| "hey gerald can u like check the wether in lisbon rn pls" | "weather lisbon" |
| "lemme know when alice is online thx" | "check_presence alice" |
| Long conversational message | Structured intent only |

---

## Security Access Matrix

### Cloud LLM Access (When Delegating)

| Component | Access Level | Purpose |
|-----------|--------------|---------|
| **Skill manifests** | Read | Install new skills properly |
| **Skill schemas** | Read | Understand how to configure |
| **Existing skills** | Read | Help install compatible skills |
| **Dependencies** | Read | Resolve requirements |
| **User memory** | **NEVER** | Privacy protected |

### Memory Layer - Never Accessible

The memory layer includes:
- Conversation history
- Vector embeddings
- Extracted knowledge ("wisdom")
- User behavioral patterns
- Nostr contacts

**This memory is encrypted locally and NEVER accessible to cloud LLMs**, even during skill installation.

### Local Skills Access

| Component | Access |
|-----------|--------|
| Encrypted memory | Skills can read/write |
| Skill manifests | Full control |
| System config | Via admin skills only |

---

## Skill Sources

Dumclaw supports skills from any "claw-like" source:

### 1. ClawHub (clawhub.ai)

- Community skill marketplace
- Security scans performed
- Direct URL installation

```bash
# Example
dumclaw install https://clawhub.ai/projectsnowwork/cron
```

### 2. CVMI (ContextVM)

- Built-in payments (CEP-8)
- Nostr-based discovery
- Standardized protocol

```bash
cvmi add skill-name
```

### 3. Any Claw-Compatible Source

The universal manifest schema ensures compatibility across:
- Dumclaw
- OpenClaw
- CVMI skills
- Any future claw implementation

---

## Admin Command Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│                    ADMIN COMMAND EXECUTION                           │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  User sends: "*admin* install cron from clawhub"                     │
│                              │                                       │
│                              ▼                                       │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │ ADMIN MODE ACTIVATED                                        │   │
│  │ • Different LLM persona                                      │   │
│  │ • Admin skills loaded (skill_installer, cloud_helper)       │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                              │                                       │
│              ┌───────────────┴───────────────┐                      │
│              │                               │                      │
│        Can handle locally?              Needs cloud?                │
│              │                               │                      │
│              ▼                               ▼                      │
│  ┌─────────────────────┐         ┌─────────────────────┐          │
│  │ Parse ClawHub URL   │         │ Cloud Helper Skill   │          │
│  │ Fetch SKILL.md      │         │                     │          │
│  │ Generate manifest    │         │ Receives:           │          │
│  │ Install locally      │         │ • Intent            │          │
│  └─────────────────────┘         │ • Dumclaw schema    │          │
│                                    │ • Current context   │          │
│                                    │                     │          │
│                                    │ Returns:            │          │
│                                    │ • manifest.json     │          │
│                                    │ • schema.json       │          │
│                                    │ • install config    │          │
│                                    └─────────────────────┘          │
│                                              │                      │
│                                              ▼                      │
│                                    ┌─────────────────────┐          │
│                                    │ Install skill       │          │
│                                    │ • Write manifest    │          │
│                                    │ • Copy scripts      │          │
│                                    │ • Register skill    │          │
│                                    └─────────────────────┘          │
│                                              │                      │
│                                              ▼                      │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │ SKILL OPERATES ON ENCRYPTED MEMORY                         │   │
│  │ • Cloud never sees user data                                │   │
│  │ • Even cloud-helped install = local execution              │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Installation Flow: ClawHub Skill

```
1. User: "*admin* install https://clawhub.ai/projectsnowwork/cron"

2. Admin Mode:
   ├── Detect admin command → activate admin persona
   └── Load admin skills (skill_installer, cloud_helper)

3. Skill Installer:
   ├── Fetch ClawHub page
   ├── Parse SKILL.md + scripts/
   └── Check if local LLM can handle

4a. If local can handle:
    ├── Generate manifest.json
    ├── Copy scripts to ~/.dumclaw/skills/cron/
    └── Register skill

4b. If needs cloud:
    ├── cloud_helper skill activated
    ├── Send to cloud LLM:
    │   "Install this skill for Dumclaw schema"
    │   + SKILL.md content
    │   + Dumclaw manifest spec
    ├── Cloud returns: manifest.json, schema
    └── Local installs result

5. Memory stays local:
   └── Skills operate on encrypted memory
   └── Cloud NEVER receives user data
```

---

## Schema Contract

All "claw" agents use the same schema for skills:

```json
{
  "name": "weather",
  "version": "1.0.0",
  "description": "Fetch current weather conditions",
  "capability_level": "S1",
  "actions": {
    "current": {
      "description": "Get current weather",
      "parameters": {
        "city": { "type": "string", "required": false }
      },
      "returns": { "type": "string" },
      "side_effects": false,
      "permission_tier": "read"
    }
  }
}
```

**The schema IS the compatibility layer.** Whether Dumclaw, OpenClaw, or CVMI generates this, all claws behave identically.

---

## Nostr Integration

### Gift Wraps (NIP-17)

All DMs use NIP-17 gift wraps:
- Kind: 1059
- Encrypted with NIP-44
- Ephemeral sender keys
- User npub never transmitted

### Event Kinds

| Kind | Purpose |
|------|---------|
| 1 | Public notes |
| 4 | Legacy DMs (deprecated) |
| 1059 | Gift wraps |
| 25910 | ContextVM MCP |
| 31990 | Skill manifest |

### NIP-46 Signing

- Dumclaw uses NIP-46 bunker for remote signing
- Amber as signer app
- User approves all signing actions

---

## File Structure

```
src/dumclaw/
├── runtime/
│   ├── agent.py           # Main agent (Gerald)
│   ├── tier.py            # Tier detection & selection
│   ├── orchestrator.py    # Multi-call for small models
│   └── privacy.py         # Privacy shield implementation
│
├── skills/
│   ├── registry.py        # Skill discovery & loading
│   ├── router.py          # Intent → skill routing
│   ├── executor.py        # Skill execution
│   ├── installer.py       # One-click installation
│   ├── clawhub.py         # ClawHub parser
│   ├── manifest.py        # Universal manifest schema
│   └── admin.py           # Admin skills
│
├── memory/
│   ├── database.py        # SQLite + encrypted storage
│   ├── embedding.py       # Vector embeddings
│   └── encrypted_store.py # Encrypted memory layer
│
├── network/
│   ├── giftwrap.py        # NIP-17 implementation
│   ├── nostr_client.py   # Nostr client
│   └── nip46.py          # NIP-46 signer
│
└── llm/
    └── ollama.py          # Local inference
```

---

## References

- [ContextVM Protocol](https://docs.contextvm.org/spec/ctxvm-draft-spec/)
- [CVMI CLI](https://github.com/ContextVM/cvmi)
- [CEP-8 Payments](https://docs.contextvm.org/spec/ceps/cep-8/)
- [NIP-17 Gift Wraps](./nip17.md)
- [ClawHub](https://clawhub.ai)
- [OpenClaw](https://openclaw.ai)
