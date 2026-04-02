# Mode Differentiation Plan

> **Philosophy**: "LLM is interface. Memory is intelligence."
> 
> **Note**: We are building the **wiring/ground layer**, not the agents. Agents (tutor, messages, comments) will be built on top of this infrastructure.

---

## The Real Mode Differentiation

| Mode | Hardware | Model | Purpose |
|------|---------|-------|---------|
| **Dum** | Old/dying devices | Small (350m-3b) | Ground layer - structured JSON output, two-cycle execution, voice response |
| **Agent** | Modern hardware | 7b+ with tools | Full local capability, ContextVM MCP integration |
| **Pro** | Any | Cloud + optimization | Token savings, CVMI structuring via Nostr, smart routing |

---

## Core Philosophy

```
Dum:    Ground layer - wiring for future agents, structured JSON, two-cycle execution
Agent:  State of the art local model + tools + ContextVM MCPs
Pro:    CVMI via Nostr web of trust for prompt structuring + smart routing
```

---

## CVMI vs ContextVM

These are different things:

```
CVMI:      Remote structuring service via Nostr web of trust
           └── NOT local - external trusted service
           └── Used by Pro mode for prompt optimization
           └── Accessed via `cvmi use <npub>` CLI subprocess

ContextVM: MCP marketplace via Nostr
           └── Ability to purchase/rent MCP skills
           └── Payment via Lightning (CEP-8)
           └── Accessed via ContextVM SDK/npm
           └── Separate from CVMI
```

---

## Dum Mode: Structured JSON + Two-Cycle Execution

```
Old laptop (2GB RAM, 2015) + Dumclaw
     ↓
Model generates JSON (structured output)
     ↓
Python parses JSON → executes skill
     ↓
Skill result → model (cycle 2)
     ↓
Gerald speaks in voice
     ↓
Memory stored (encrypted, session)
```

### Dum Mode: JSON Structure (Dynamic Based on Task Complexity)

```python
# Simple task
{"action": "send_dm", "contact": "alice", "message": "Hello"}

# Complex task  
{"action": "send_dm", "contact": "alice", "hint": "be friendly", "args": {...}}
```

### Dum Mode: Two-Cycle Flow

```
┌─────────────────────────────────────────────────────────────┐
│ CYCLE 1                                                      │
│                                                              │
│ User message → model                                         │
│     ↓                                                        │
│ Model outputs JSON (structured output)                       │
│     ↓                                                        │
│ Python parses JSON                                           │
│     ↓                                                        │
│ Skill execution (send_dm, post_note, etc.)                 │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│ CYCLE 2                                                      │
│                                                              │
│ Skill result → model (with message hint: "respond in voice") │
│     ↓                                                        │
│ Model responds as Gerald                                     │
│     ↓                                                        │
│ Response returned to user                                    │
└─────────────────────────────────────────────────────────────┘
```

### Dum Mode: Second Cycle Context

- Model has **full context** (skill executed + result)
- But model just needs to **respond in Gerald's voice**
- Small model (3b) can handle this
- Guarantees 100% execution

### Dum Mode: Skills Are Expressions

```
send_dm:    JSON output → Python parses → skill executes → Gerald speaks
post_note:  JSON output → Python parses → skill executes → Gerald speaks
reply:      JSON output → Python parses → skill executes → Gerald speaks
```

---

## Agent Mode: Full Local Power

```
Modern hardware (8GB+ RAM) + Agent mode
     ↓
Full state of the art model + tools
     ↓
Native tool calling (7b+ models)
     ↓
ContextVM ready - purchase/rent Nostr MCPs
     ↓
Built on Dum's ground layer wiring
```

### Agent Mode Responsibilities

1. **Native tool calling** - Full tool execution
2. **ContextVM integration** - Connect to Nostr MCP marketplace
3. **Complex reasoning** - 7b+ models
4. **Memory access** - Full read/write

---

## Pro Mode: CVMI + Smart Routing

```
Any hardware + Pro mode
     ↓
CVMI (remote, via Nostr web of trust) structures prompts
     ↓
Token optimization before cloud submission
     ↓
Smart routing: Local vs ContextVM MCP vs Cloud
     ↓
Save tokens, reduce costs
```

### Pro Mode Responsibilities

1. **CVMI structuring** - Remote service optimizes prompts
2. **Data selection** - Decide what to include
3. **Smart routing** - Local vs ContextVM MCP vs Cloud
4. **Token savings** - Optimize before submission

---

## Memory Architecture

### All Modes: Shared Memory Principles

```
• Ongoing/long-term memory - all modes
• Session-only users - can call back sessions or start new
• No sensitive data encryption - easy access, local only
• All conversations saved separately - encrypted
• Modes can share session memory
```

### Memory Layers

```
┌─────────────────────────────────────────────────────────────┐
│ MEMORY STORE                                                 │
│                                                              │
│ ┌───────────────┐  ┌───────────────┐  ┌───────────────┐    │
│ │   Dum Layer   │  │  Agent Layer  │  │   Pro Layer   │    │
│ │  (separate)   │  │  (separate)   │  │  (separate)   │    │
│ └───────────────┘  └───────────────┘  └───────────────┘    │
│                                                              │
│              User can share sessions between modes            │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## What We're Building (Wiring)

```
┌─────────────────────────────────────────────────────────────┐
│                    DUMCLAW GROUND LAYER                      │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐      │
│  │ Dum Wiring  │    │Agent Wiring │    │ Pro Wiring  │      │
│  ├─────────────┤    ├─────────────┤    ├─────────────┤      │
│  │ • JSON parse│    │ • Tools    │    │ • CVMI tool │      │
│  │ • 2-cycle  │    │ • ContextVM│    │ • Routing   │      │
│  │ • Voice    │    │ • Complex  │    │ • Structuring│     │
│  │ • Simple   │    │ • 7b+     │    │ • Smart     │      │
│  └─────────────┘    └─────────────┘    └─────────────┘      │
│                                                              │
│  ┌─────────────────────────────────────────────────────┐    │
│  │                  MEMORY STORE                         │    │
│  │  • Separate layers per mode                           │    │
│  │  • User can share sessions                            │    │
│  │  • All encrypted, session-based                       │    │
│  └─────────────────────────────────────────────────────┘    │
│                                                              │
│  Future agents built on top:                                │
│  • Tutor Agent    (learns, builds memory)                   │
│  • Messages Agent (handles DMs in voice)                     │
│  • Comments Agent (handles posts in voice)                   │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## Current Architecture

### What Already Exists

| Component | Location | Status |
|-----------|----------|--------|
| Tier system | `config/__init__.py` | ✅ `llm.tier` config |
| Per-tier models | `config/__init__.py` | ✅ `model_dum`, `model_agent`, `model_pro` |
| Skills registry | `skills/__init__.py` | ✅ `SKILLS_REGISTRY` |
| Skill execution | `skills/__init__.py` | ✅ `execute_skill()` |
| Tool functions | `skills/__init__.py` | ✅ `get_tools_functions()` |
| Agent loop | `runtime/agent.py` | ✅ `chat()` with tool loop |
| Admin-only skills | `skills/base.py` | ✅ `_admin_only` flag |
| Cloud config | `config/__init__.py` | ✅ `cloud.endpoint`, `cloud.api_key` |

### Current Gaps

1. **No mode-aware tool filtering** - All tools passed to all modes
2. **No skill scope per mode** - Can't differentiate Dum/Agent/Pro access
3. **No Dum mode structured output** - Need JSON parsing + two-cycle flow
4. **No CVMI integration** - Pro mode can't use CVMI via Nostr
5. **No ContextVM integration** - Can't purchase/rent Nostr MCPs
6. **No separate memory layers** - Memory not per-mode

---

## Implementation Plan

### Phase 1: Skill Scope System

#### 1.1 Skill Scope (`skills/base.py`)

```python
from dataclasses import dataclass, field
from typing import Set

@dataclass
class SkillScope:
    """Defines which modes can access a skill."""
    modes: Set[str] = field(default_factory=lambda: {"dum", "agent", "pro"})
    user_enabled: bool = True
    requires_confirmation: bool = False
    routing: Set[str] = field(default_factory=lambda: {"local"})  # local, cvmi, cloud

class BaseSkill(ABC):
    @property
    def scope(self) -> SkillScope:
        return SkillScope()

    @property
    def admin_only(self) -> bool:
        return self._admin_only
```

#### 1.2 Example Skill Scoping

```python
class DMSkill(BaseSkill):
    @property
    def scope(self) -> SkillScope:
        return SkillScope(
            modes={"dum", "agent", "pro"},
            routing={"local"}
        )

class MemorySearchSkill(BaseSkill):
    _admin_only = True

    @property
    def scope(self) -> SkillScope:
        return SkillScope(
            modes={"agent", "pro"},
            requires_confirmation=True,
            routing={"local"}
        )

class WebSearchSkill(BaseSkill):
    @property
    def scope(self) -> SkillScope:
        return SkillScope(
            modes={"agent", "pro"},
            routing={"cvmi", "cloud"}  # Not local
        )
```

#### 1.3 Registry Filtering (`skills/__init__.py`)

```python
def get_skills_for_mode(mode: str) -> list[BaseSkill]:
    """Get skills available for a specific mode."""
    return [
        skill for skill in SKILLS_REGISTRY.values()
        if mode in skill.scope.modes and skill.scope.user_enabled
    ]

def get_tools_for_mode(mode: str) -> list[Any]:
    """Get tool functions for a specific mode."""
    skills = get_skills_for_mode(mode)
    return [_create_tool_function(skill) for skill in skills]
```

---

### Phase 2: Dum Mode - Structured JSON + Two-Cycle

#### 2.1 Dum Mode Output Parser (`runtime/parsers/dum_parser.py`)

```python
import json
import re
from typing import Any

class DumOutputParser:
    """Parse JSON output from Dum mode model."""

    def parse(self, text: str) -> dict[str, Any] | None:
        """Extract JSON from model output.
        
        Handles:
        - Pure JSON: {"action": "...", ...}
        - JSON in markdown: ```json {"action": "..."} ```
        - JSON with extra text
        """
        # Try direct JSON parse first
        try:
            return json.loads(text.strip())
        except json.JSONDecodeError:
            pass
        
        # Try extracting from markdown code block
        match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
        
        # Try finding JSON object anywhere in text
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
        
        return None

    def validate_action(self, data: dict) -> tuple[bool, str | None]:
        """Validate parsed action has required fields."""
        if "action" not in data:
            return False, "Missing 'action' field"
        
        action = data["action"]
        if action == "send_dm":
            if "message" not in data:
                return False, "send_dm requires 'message'"
            return True, None
        
        if action == "post_note":
            if "content" not in data:
                return False, "post_note requires 'content'"
            return True, None
        
        # Unknown action - let skill decide
        return True, None
```

#### 2.2 Dum Mode Agent (`runtime/agent.py`)

```python
class DumclawAgent:
    def __init__(self, config: Config, ...):
        self.config = config
        self.parser = DumOutputParser()

    async def chat_dum(self, message: str, context: str = "") -> str:
        """Dum mode: Structured JSON output, two-cycle execution."""
        
        # CYCLE 1: Generate JSON
        system_hint = self._get_dum_system_hint(context)
        
        messages = [
            {"role": "system", "content": system_hint},
            {"role": "user", "content": message},
        ]
        
        response = await self.llm_client.chat(
            model=self.config.get("llm.model_dum", "granite4:350m"),
            messages=messages,
        )
        
        # Parse JSON from output
        action_data = self.parser.parse(response.content)
        
        if action_data:
            # Validate action
            valid, error = self.parser.validate_action(action_data)
            if valid:
                # Execute skill
                action = action_data.pop("action")
                result = await execute_skill(action, **action_data)
                
                # CYCLE 2: Gerald speaks
                return await self._voice_response(result, action, context)
            else:
                return f"Error: {error}"
        
        # No JSON - model just responded in voice
        return response.content

    async def _voice_response(self, result: SkillResult, action: str, context: str) -> str:
        """CYCLE 2: Model responds as Gerald with result."""
        
        system_hint = f"""You are {self.config.get("agent.name", "Gerald")}, 
{self.config.get("agent.persona", "grumpy")} AI assistant.

Skill '{action}' executed. Result: {result.message}

Respond as Gerald would - in your voice, brief and to the point."""
        
        messages = [
            {"role": "system", "content": system_hint},
            {"role": "user", "content": "Acknowledge the result to the user."},
        ]
        
        response = await self.llm_client.chat(
            model=self.config.get("llm.model_dum"),
            messages=messages,
        )
        
        return response.content

    def _get_dum_system_hint(self, context: str) -> str:
        """Generate system hint for Dum mode."""
        name = self.config.get("agent.name", "Gerald")
        persona = self.config.get("agent.persona", "grumpy")
        
        return f"""You are {name}, a {persona} AI assistant.

IMPORTANT: When user asks you to do something (send message, post note, etc.), 
respond ONLY with valid JSON. No other text.

Available actions:
- send_dm: {{"action": "send_dm", "contact": "name", "message": "text"}}
- post_note: {{"action": "post_note", "content": "text"}}

Example:
User: "Send a DM to Alice saying hi"
Response: {{"action": "send_dm", "contact": "alice", "message": "hi"}}

Respond with JSON only:"""
```

---

### Phase 3: Agent Mode - Native Tools

#### 3.1 Agent Mode Agent

```python
async def chat_agent(self, message: str) -> str:
    """Agent mode: Full tool calling."""
    tools = self.get_tools("agent")
    return await self._execute(message, self.config.get("llm.model_agent"), tools, max_calls=5)
```

---

### Phase 4: Pro Mode - CVMI + Routing

#### 4.1 CVMI Client (`network/cvmi_client.py`)

```python
import asyncio
import json
from subprocess import Popen, PIPE

class CVMIClient:
    """Connect to CVMI servers via Nostr using CLI subprocess."""

    async def connect(self, server_npub: str, relays: list[str] | None = None) -> bool:
        """Connect via `cvmi use <npub>`."""
        relays = relays or self.config.get("network.relays", ["wss://relay.snort.social"])

        self._process = await asyncio.create_subprocess_exec(
            "npx", "cvmi", "use", server_npub,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        self._connected_server = server_npub
        return True

    async def call_tool(self, name: str, args: dict) -> SkillResult:
        """Call tool on remote CVMI server."""
        request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": args}
        }

        self._process.stdin.write((json.dumps(request) + "\n").encode())
        await self._process.stdin.drain()

        line = await self._process.stdout.readline()
        response = json.loads(line.decode())

        return SkillResult(
            success="error" not in response,
            message=response.get("result", {}).get("content", [{}])[0].get("text", ""),
            data=response,
        )

    async def disconnect(self):
        if self._process:
            self._process.terminate()
            await self._process.wait()
        self._connected_server = None
```

#### 4.2 Pro Mode Router

```python
class ProRouter:
    """Route execution in Pro mode."""

    def __init__(self, config: Config):
        self.config = config
        self._cvmi = None

    async def route(self, skill_name: str, args: dict) -> SkillResult:
        """Route skill execution based on routing config."""
        skill = get_skill(skill_name)
        routing_options = skill.scope.routing

        prefs = {
            "local": self.config.get("pro.routing_local", True),
            "cvmi": self.config.get("pro.routing_cvmi", False),
            "cloud": self.config.get("pro.routing_cloud", False),
        }

        for target in ["local", "cvmi", "cloud"]:
            if target in routing_options and prefs.get(f"routing_{target}"):
                return await self._execute_via(skill_name, args, target)

        return await execute_skill(skill_name, **args)

    async def _execute_via(self, skill_name: str, args: dict, target: str) -> SkillResult:
        match target:
            case "local":
                return await execute_skill(skill_name, **args)
            case "cvmi":
                return await self._cvmi.call_tool(skill_name, args)
            case "cloud":
                return await self._execute_cloud(skill_name, args)
```

---

### Phase 5: Memory System Refactor

#### 5.1 Mode-Specific Memory Layers

```python
class MemoryStore:
    """Memory store with separate layers per mode."""
    
    def __init__(self, config: Config):
        self.config = config
        self._layers = {
            "dum": EncryptedLayer(),
            "agent": EncryptedLayer(),
            "pro": EncryptedLayer(),
        }
        self._shared_session: dict | None = None
    
    def store(self, mode: str, content: str, session_id: str = None):
        """Store in mode-specific layer."""
        self._layers[mode].store(content, session_id)
    
    def retrieve(self, mode: str, query: str, session_id: str = None) -> list[str]:
        """Retrieve from mode-specific layer."""
        return self._layers[mode].search(query, session_id)
    
    def share_with_mode(self, source_mode: str, target_mode: str):
        """Share session memory with another mode."""
        # Implementation for session sharing
        pass
    
    def get_shared_session(self) -> dict | None:
        """Get shared session across modes."""
        return self._shared_session
```

---

## Config Additions

```python
DEFAULT_CONFIG = {
    # ... existing ...

    "llm": {
        "model_dum": "granite4:350m",
        "model_agent": "deepseek-coder-v2:16b",
        "model_pro": "deepseek-coder-v2:16b",
    },

    "pro": {
        "routing_local": True,
        "routing_cvmi": False,
        "routing_cloud": False,
        "cvmi_servers": [],  # CVMI server npubs via Nostr
        "contextvm_servers": [],  # ContextVM MCP npubs
        "require_confirmation": True,
    },

    "memory": {
        "separate_layers": True,  # Separate memory per mode
        "session_sharing": False,  # User can enable
    },
}
```

---

## File Changes Summary

| File | Action | Purpose |
|------|--------|---------|
| `skills/base.py` | MODIFY | Add `SkillScope`, `routing` |
| `skills/__init__.py` | MODIFY | Add `get_skills_for_mode()`, `get_tools_for_mode()` |
| `runtime/agent.py` | MODIFY | Add `chat_dum()`, `chat_agent()`, `chat_pro()` |
| `runtime/parsers/dum_parser.py` | CREATE | Dum mode JSON parsing |
| `network/cvmi_client.py` | CREATE | CVMI CLI subprocess client |
| `runtime/pro_router.py` | CREATE | Pro mode routing logic |
| `memory/multi_layer.py` | CREATE | Mode-specific memory layers |
| `config/__init__.py` | MODIFY | Add `pro` config section |

---

## What We Are NOT Building (Future)

These are built on top of this ground layer:

```
├── Tutor Agent       - Learns from interactions, builds memory
├── Messages Agent    - Handles DMs in Gerald's voice
├── Comments Agent    - Handles posts in Gerald's voice
├── Gerald's Persona  - Personality layer
└── Memory Layers     - Specific memory structures per agent
```

---

## Testing Checklist

- [ ] Dum mode: Model outputs valid JSON
- [ ] Dum mode: Python parses JSON correctly
- [ ] Dum mode: Skill executes after parse
- [ ] Dum mode: Cycle 2 - Gerald responds in voice
- [ ] Dum mode: Tool filtering works
- [ ] Agent mode: Full tool calling works
- [ ] Pro mode: CVMI CLI connects via subprocess
- [ ] Pro mode: Routing to CVMI/ContextVM/Cloud works
- [ ] Memory: Separate layers per mode
- [ ] Memory: Session sharing between modes works
- [ ] Mode switching works correctly
