# Dumclaw v2.2 Implementation Tasks

> **Last Updated:** 2026-03-25  
> **Status:** READY TO BUILD

---

## Priority 1: Foundation

### 1.1 Update Skill Manifest Schema
- [x] Add `capabilities.tier` field (minimal|agent|pro)
- [x] Add `capabilities.min_model` field (500m|1b|3b|7b)
- [x] Add `capabilities.execution` field (llm_only|direct_execute|hybrid)
- [x] Add `triggers` field for intent routing
- [x] Add `max_skill_slot_cost` field
- [x] Update `skills/manifest.py`
- [x] **Skill names = user trigger phrases** (post, dm, weather, etc.)

### 1.2 Tier Detection System
- [x] Create `runtime/tier.py`
- [x] Detect model size on startup
- [x] Auto-select tier (T0/T1/T2)
- [x] Agent tier: ~20B ideal, 9B with limited skills
- [x] Set MAX_SKILLS based on tier
- [x] Config override option

### 1.3 Skill Router
- [x] Create `skills/router.py`
- [x] Implement **intent + expression matching**
- [x] Match user expressions: "post" → public_post, "dm alice" → dm, etc.
- [x] **Fallback chain**: LLM → keyword match → explicit prompt → reject
- [x] Limit to MAX_SKILLS slots
- [x] Support trigger list from manifest
- [x] Cache most-used skills
- [x] **LLM babysitting**: validate LLM output, catch mistakes, user correction

---

## Priority 2: Security Layer

### 2.1 Encrypted Memory Store
- [ ] Review current memory/database.py
- [ ] Ensure encryption at rest
- [ ] Verify cloud cannot access (even encrypted)
- [ ] Document encryption method

### 2.2 Access Control
- [ ] Create `memory/access_control.py`
- [ ] Define what skills can access what
- [ ] Admin skills require explicit activation
- [ ] Log all memory access

### 2.3 Cloud Isolation
- [ ] Verify cloud LLM never receives memory
- [ ] Test that skills operate on encrypted data
- [ ] Document security properties

---

## Priority 3: Admin Mode

### 3.1 SkillWrapper Framework
- [x] Create `skills/wrapper.py`
- [x] Define Requirement, Permission dataclasses
- [x] SkillWrapper class with requirements, permissions, data
- [x] WrapperRegistry for managing all wrappers
- [x] **THE framework for admin-level cloud execution**

### 3.2 Skill Onboarding
- [x] Create `skills/onboarding.py`
- [x] OnboardingFlow class
- [x] Initial prompts: npub, contacts, cloud
- [x] Skill setup based on permissions

### 3.3 Admin Command Detection
- [ ] Update `runtime/agent.py`
- [ ] Detect `*admin*` trigger
- [ ] Switch to admin persona
- [ ] Load admin skills only
- [ ] Return to normal after command

### 3.4 Cloud Helper Skill
- [ ] Create cloud delegation prompt
- [ ] Send only: intent + schema + context
- [ ] Receive only: manifest + schema
- [ ] Never send memory data

---

## Priority 4: Skill Installation

### 4.1 ClawHub Parser
- [ ] Create `skills/clawhub.py`
- [ ] Fetch ClawHub page
- [ ] Parse SKILL.md
- [ ] Extract scripts/
- [ ] Convert to Dumclaw manifest

### 4.2 CVMI Integration
- [ ] Review `contextvm/client.py`
- [ ] Add skill installation via CVMI
- [ ] Support CVMI skill discovery

### 4.3 Universal Installer
- [ ] Update `skills/installer.py`
- [ ] Support ClawHub URLs
- [ ] Support CVMI
- [ ] Support local directories
- [ ] Validate manifest before install

---

## Priority 5: Privacy Documentation

### 5.1 Update docs/privacy.md
- [ ] Add three-layer privacy model diagram
- [ ] Document what cloud sees vs doesn't see
- [ ] Add LLM role explanation
- [ ] Update security checklist

### 5.2 Update VISION.md
- [ ] Add tier definitions
- [ ] Add skill architecture section
- [ ] Add privacy shield details

---

## Priority 6: Testing

### 6.1 Unit Tests
- [ ] Test tier detection
- [ ] Test skill router matching
- [ ] Test manifest validation
- [ ] Test ClawHub parser

### 6.2 Integration Tests
- [ ] Test admin command flow
- [ ] Test skill installation
- [ ] Test memory isolation
- [ ] Test gift wrap privacy

---

## Backlog

- [ ] Web UI for skill management
- [ ] Mobile interface
- [ ] Multi-device sync
- [ ] Skill ratings via Nostr
- [ ] Web of trust integration

### Future: Dumclaw Terminal
- [ ] IDE-like terminal interface for large local models
- [ ] Direct interaction with models via terminal
- [ ] Could integrate with VS Code, Neovim, etc.
- [ ] Similar to Claude Code, Goose, etc.
- [ ] Local-first, Nostr-connected CLI tool

---

## Completed ✅

- [x] NIP-17 Gift Wraps
- [x] NIP-46 Remote Signing
- [x] LLM Integration (Ollama)
- [x] Basic Memory System
- [x] Config System
- [x] Skill Manifest Schema v2.0 (triggers, tiers, execution modes)
- [x] Tier Detection System (minimal/agent/pro)
- [x] Skill Router with intent + expression matching
- [x] SkillWrapper Framework (requirements, permissions, data)
- [x] Skill Onboarding Flow
- [x] docs/WHY_DUMCLAW.md (for LLM context)
- [x] docs/ARCHITECTURE.md

---

## File Dependencies

```
docs/ARCHITECTURE.md (created) ──────► Reference for all implementation

skills/manifest.py ─────────────────► Used by:
  ├── skills/installer.py
  ├── skills/router.py (new)
  ├── skills/clawhub.py (new)
  └── skills/admin.py (new)

runtime/tier.py (new) ──────────────► Used by:
  ├── runtime/agent.py
  └── skills/router.py

memory/ ─────────────────────────────► Protected from cloud:
  ├── database.py
  ├── embedding.py
  └── encrypted_store.py (enhance)

skills/ ──────────────────────────────► Admin access only:
  ├── admin.py (new)
  └── installer.py (enhance)
```

---

## Notes

- Schema version: Just "Skills" - users may never know they're using Nostr
- All "claw" agents use same schema = universal compatibility
- Security: Cloud can read skills, never memory
- Tier system allows Dumclaw on any device
