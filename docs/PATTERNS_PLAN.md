# Dumclaw Plan: TENEX Patterns for Local Model Competitiveness

## Overview

This document outlines how TENEX patterns can make Dumclaw competitive with larger models even on a 22b local model.

---

## Priority 1: Context Management (For 22b Local Model)

### Why It Matters

A 22b local model has limited context window compared to cloud models. TENEX's context management strategies prevent overflow and maximize effective context.

### Strategies to Implement

#### 1.1 Token Budget Management

**TENEX Pattern:**
- Default 40,000 token budget (configurable)
- Warning at 70% utilization
- Compaction at 90% utilization

**Dumclaw Implementation:**

```python
# src/dumclaw/runtime/token_budget.py

class TokenBudget:
    def __init__(self, max_tokens: int = 8192):  # 22b typical context
        self.max_tokens = max_tokens
        self.warning_threshold = 0.7
        self.compaction_threshold = 0.9
    
    def get_budget_status(self, current_tokens: int) -> dict:
        utilization = current_tokens / self.max_tokens
        return {
            "utilization": utilization,
            "remaining": self.max_tokens - current_tokens,
            "should_warn": utilization >= self.warning_threshold,
            "should_compact": utilization >= self.compaction_threshold,
        }
```

#### 1.2 Tool Result Decay

**TENEX Pattern:**
- Replace older tool results with lightweight placeholders
- Format: `[toolName was used, id: xxx -- use fs_read(tool: "xxx") to retrieve]`
- Saves ~1,600 tokens per decay

**Dumclaw Implementation:**

```python
# src/dumclaw/runtime/tool_decay.py

TOOL_RESULT_PLACEHOLDER = "[{tool_name} was used, id: {result_id} -- use retrieve_tool(id='{result_id}') to get full result]"

def decay_tool_result(tool_result: str, tool_name: str, result_id: str) -> str:
    """Replace tool result with lightweight placeholder."""
    return TOOL_RESULT_PLACEHOLDER.format(
        tool_name=tool_name,
        result_id=result_id
    )

def should_decay(tool_results: list, current_count: int, threshold: int = 5) -> bool:
    """Decay oldest tool results when threshold exceeded."""
    return current_count > threshold
```

#### 1.3 Conversation Compaction

**TENEX Pattern:**
- At 90% token budget, summarize conversation
- Summary format includes: Task, Completed, Important Findings, Failures, Tool Use, Open Issues, Next Steps
- Falls back to deterministic summary if LLM fails

**Dumclaw Implementation:**

```python
# src/dumclaw/runtime/compaction.py

COMPACTION_PROMPT = """Summarize this conversation concisely:
- Task: What the user wanted
- Completed: What was done
- Important Findings: Key discoveries
- Failures: What didn't work
- Tool Use: What tools were used and their results
- Open Issues: What remains
- Next Steps: Suggested next actions

Keep summary under 500 tokens."""

async def compact_conversation(messages: list, llm) -> str:
    """Summarize conversation when approaching context limit."""
    conversation_text = format_messages(messages)
    response = await llm.chat([
        {"role": "system", "content": COMPACTION_PROMPT},
        {"role": "user", "content": conversation_text}
    ])
    return response.content
```

#### 1.4 Scratchpad for Working Notes

**TENEX Pattern:**
- Persists working memory notes across turns
- Force scratchpad mode at 70% utilization
- Stored per-agent in conversation state

**Dumclaw Implementation:**

```python
# src/dumclaw/runtime/scratchpad.py

class Scratchpad:
    def __init__(self):
        self.notes: list[str] = []
    
    def add_note(self, note: str):
        self.notes.append(note)
    
    def get_notes(self) -> str:
        return "\n".join(f"- {n}" for n in self.notes)
    
    def clear(self):
        self.notes = []
    
    def should_activate(self, token_utilization: float, threshold: float = 0.7) -> bool:
        return token_utilization >= threshold
```

### Summary: Context Management Priority

| Strategy | Tokens Saved | Implementation Priority |
|----------|--------------|------------------------|
| Token budget | Prevents overflow | HIGH |
| Tool result decay | ~1600 tokens/result | HIGH |
| Conversation compaction | Keeps working context | MEDIUM |
| Scratchpad | Maintains state | MEDIUM |

---

## Priority 2: Tool Permissions (For Pro Mode Safety)

### Why It Matters

Pro mode gives LLM more freedom. Tool permissions prevent malicious or unintended tool use.

### TENEX Pattern

```yaml
# Skill frontmatter
---
name: my-skill
description: Does X
only-tools:
  - ask
  - delegate
allow-tools:
  - shell
deny-tools:
  - kill
---
```

**Tag formats (Nostr events):**
- `["only-tool", "tool_name"]` - Replaces all tools with exactly these
- `["allow-tool", "tool_name"]` - Adds tool to agent's default set
- `["deny-tool", "tool_name"]` - Removes tool from agent's default set

### Dumclaw Implementation

```python
# src/dumclaw/runtime/tool_permissions.py

from enum import Enum
from typing import Optional

class ToolPermissionMode(Enum):
    ONLY = "only"      # Exact tool set
    ALLOW = "allow"    # Additive
    DENY = "deny"      # Subtractive

class ToolPermissions:
    def __init__(self):
        self.only_tools: set[str] = set()
        self.allow_tools: set[str] = set()
        self.deny_tools: set[str] = set()
    
    @classmethod
    def from_manifest(cls, manifest: dict) -> "ToolPermissions":
        """Parse from skill manifest."""
        perms = cls()
        if "only_tools" in manifest:
            perms.only_tools = set(manifest["only_tools"])
        if "allow_tools" in manifest:
            perms.allow_tools = set(manifest["allow_tools"])
        if "deny_tools" in manifest:
            perms.deny_tools = set(manifest["deny_tools"])
        return perms
    
    def apply(self, base_tools: list[str]) -> list[str]:
        """Apply permissions to base tool set."""
        if self.only_tools:
            # ONLY mode - exact tool set, no auto-injection
            return list(self.only_tools)
        
        # Start with base tools
        result = set(base_tools)
        
        # Apply allow (additive)
        result.update(self.allow_tools)
        
        # Apply deny (subtractive)
        result.difference_update(self.deny_tools)
        
        return list(result)
```

---

## Priority 3: Multi-Agent (For Pro Mode Expansion)

### Why It Matters

Future Pro mode could spawn specialized sub-agents for complex tasks.

### TENEX Patterns

#### 3.1 RAL (Requested Agent Level) Delegation

```python
# src/dumclaw/multi_agent/ral.py

class RAL:
    def __init__(self, agent_id: str, conversation_id: str):
        self.agent_id = agent_id
        self.conversation_id = conversation_id
        self.pending_delegations: list[Delegation] = []
        self.completed_delegations: list[Delegation] = []
    
    async def delegate(self, target_agent: str, prompt: str, skills: list[str] = None) -> str:
        """Spawn sub-agent for subtask."""
        delegation_id = generate_id()
        delegation = Delegation(
            id=delegation_id,
            target=target_agent,
            prompt=prompt,
            skills=skills,
            status="pending"
        )
        self.pending_delegations.append(delegation)
        await self._publish_delegation(delegation)
        return delegation_id
    
    async def handle_delegation_response(self, delegation_id: str, response: str):
        """Process response from delegated agent."""
        for d in self.pending_delegations:
            if d.id == delegation_id:
                d.status = "completed"
                d.response = response
                self.completed_delegations.append(d)
                self.pending_delegations.remove(d)
                return
```

#### 3.2 Role Categories

```python
# src/dumclaw/multi_agent/roles.py

from enum import Enum

class AgentRole(Enum):
    ORCHESTRATOR = "orchestrator"  # Routes work, coordinates
    WORKER = "worker"              # Does the work
    REVIEWER = "reviewer"          # Evaluates quality
    DOMAIN_EXPERT = "domain_expert" # Deep domain knowledge
    GENERALIST = "generalist"      # General-purpose
```

#### 3.3 Circular Delegation Prevention

```python
# src/dumclaw/multi_agent/delegation_chain.py

def would_create_circular_delegation(
    chain: list[str],  # Current chain of agent IDs
    new_target: str    # Proposed new target
) -> bool:
    """Check if adding new_target would create A→B→C→A cycle."""
    return new_target in chain

def validate_delegation(
    parent: str,
    target: str,
    existing_delegations: list[dict]
) -> tuple[bool, str]:
    """Validate delegation before publishing."""
    # Check circular
    chain = [d["from"] for d in existing_delegations if d["to"] == parent]
    chain.append(parent)
    if would_create_circular_delegation(chain, target):
        return False, "Circular delegation detected"
    
    return True, "OK"
```

---

## Summary: Implementation Priority

| Priority | Item | From TENEX | Benefit |
|----------|------|------------|---------|
| 1 | Token budget management | Context management | Prevents overflow on 22b |
| 1 | Tool result decay | Context management | Saves ~1600 tokens/result |
| 2 | Conversation compaction | Context management | Keeps working context |
| 2 | Scratchpad | Context management | Maintains state |
| 3 | Tool permissions | Skill safeguards | Pro mode safety |
| 4 | Multi-agent RAL | Delegation | Pro mode expansion |

---

## What NOT to Take from TENEX

| TENEX Feature | Why Skip |
|---------------|----------|
| Privacy/encryption | Dumclaw already ahead |
| MCP over Nostr | Dumclaw has CVMI |
| Complex multi-agent | Single Gerald for Dum mode |
| Type-safe manifests | Your manifest.json works |

---

## Notes

- This is a thought experiment about dum → agent evolution
- Your 22b local model can be competitive with right context management
- Pro mode safety rails are for when LLM gets more freedom
- Keep local-first, privacy-native architecture
