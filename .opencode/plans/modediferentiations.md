# Mode Differentiation + Tool System Plan

> **Philosophy**: "LLM is interface. Memory is intelligence."
> **Core Principle**: "What can my old device do?"
> **Key Finding**: Less info = better for small models (70-80% success with minimal)

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    DUMCLAW CORE                               │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    │
│  │  Dum Mode   │    │ Agent Mode  │    │  Pro Mode   │    │
│  │  (Minimal)   │    │   (Tools)   │    │  (Routing)  │    │
│  └──────┬──────┘    └──────┬──────┘    └──────┬──────┘    │
│         │                   │                   │            │
│         └───────────────────┼───────────────────┘            │
│                             ▼                                │
│              ┌─────────────────────────┐                     │
│              │     TOOL ROUTER         │                     │
│              │  (Capability Detection)  │                     │
│              └─────────────────────────┘                     │
│                             │                                │
│         ┌───────────────────┼───────────────────┐          │
│         ▼                   ▼                   ▼            │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐   │
│  │    Core     │    │   Clawhub   │    │    CVMI    │   │
│  │   Skills    │    │  (User)     │    │ (Marketplace│   │
│  │ (Built-in)  │    │             │    │  via Nostr)│   │
│  └─────────────┘    └─────────────┘    └─────────────┘   │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## Core Philosophy

```
Dumclaw is completely modular:
• Skills/tools are discovered, not hardcoded
• Agent can install tools from Clawhub or CVMI
• User makes their own skills

"WHAT CAN MY OLD DEVICE DO?"
• Small model + minimal info = 70-80% success
• Less information = better for small models
• User knows device limits, keeps tasks simple
```

---

## Key Research Findings

### From MCP Ecosystem (MCPMark, MCP Atlas)

| Finding | Implication |
|---------|------------|
| Tool selection is #1 failure (47-68%) | Keep tool list minimal |
| Poor descriptions → wrong tool selection | Simple is better |
| Distractor tools cause failures | Only show relevant tools |

### From User Testing

| Approach | Success Rate |
|----------|-------------|
| Full descriptions + examples | Lower |
| Action names only | 70-80% |

---

## Dum Mode: Ultra-Minimal Tool Interface

### The Key Insight

```
WRONG: "send_dm - sends a message to a contact via Nostr"
       Example: {"action": "send_dm", "recipient": "npub1...", "message": "hello"}

RIGHT: "dm"
       Model figures out: who, what message
```

### Minimal Tool Definitions

```python
# Core tools - just action names
CORE_ACTIONS = ["dm", "post", "reply"]

# That's all small model needs
```

### Model Extracts Params

```
User: "send a message to alex asking why hes late"
     ↓
Model outputs JSON:
{"action": "dm", "contact": "alex", "message": "asking why hes late"}
     ↓
System executes
```

### Why This Works

| Factor | Explanation |
|--------|-------------|
| Small model = limited context | Less info = less confusion |
| Action names are universal | "dm", "post", "reply" = universal |
| Model knows user intent | Extracts params from message |
| Local tokens = no cost | JSON overhead is fine |

---

## Tool Lifecycle

```
┌─────────────────────────────────────────────────────────────┐
│ STEP 1: INSTALL (Cloud does this)                            │
│                                                              │
│ User: "I want to install web search tool"                  │
│     ↓                                                        │
│ Local model triggers: {"action": "install", "name": "..."} │
│     ↓                                                        │
│ Cloud analyzes + rates                                      │
│     ↓                                                        │
│ Tool installed with rating (1-10)                            │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│ STEP 2: ACTIVATE (User does this)                           │
│                                                              │
│ User browses installed tools                                 │
│     ↓                                                        │
│ User sees rating: 7/10 ⭐⭐⭐⭐⭐⭐⭐                      │
│     ↓                                                        │
│ User activates for modes                                    │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│ STEP 3: USE                                                 │
│                                                              │
│ Dum mode: Action name only → model extracts params         │
│ Agent mode: Full tool descriptions                          │
│ Pro mode: Routing to best execution path                    │
└─────────────────────────────────────────────────────────────┘
```

---

## Tool Definition Structure

### Dum Mode (Minimal)

```python
@dataclass
class DumTool:
    action: str  # "dm", "post", "reply"
    # That's all
```

### Agent/Pro Mode (Full)

```python
@dataclass
class ToolDefinition:
    name: str
    description: str           # Full description
    parameters: dict           # JSON schema
    examples: list[dict]      # Usage examples
    
@dataclass  
class ToolRating:
    rating: int               # 1-10
    complexity: int           # 1-5
    estimated_calls: int       # LLM calls needed
    miss_action_chance: float
    warning: str | None
    recommended_modes: list[str]
```

---

## Dum Mode: Two-Cycle Execution

```
┌─────────────────────────────────────────────────────────────┐
│ CYCLE 1                                                      │
│                                                              │
│ Available: dm, post, reply                                  │
│ User: "send message to alex asking why hes late"        │
│     ↓                                                        │
│ Model outputs:                                               │
│   {"action": "dm", "contact": "alex",                    │
│    "message": "asking why hes late"}                       │
│     ↓                                                        │
│ System parses + executes                                     │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│ CYCLE 2                                                      │
│                                                              │
│ Result → Model                                              │
│ Model responds as Gerald                                    │
│     ↓                                                        │
│ Response to user                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## Tool Router

### Capability Detection

```python
class ExecutionRouter:
    KNOWN_TOOL_CALLING_MODELS = {
        "qwen", "qwen2", "qwen3",
        "llama3", "llama3.1", "llama3.2", "llama3.3",
        "granite4", "mistral", "gemma2",
    }
    
    def detect_mode(self, model: str) -> ExecutionMode:
        if any(m in model.lower() for m in self.KNOWN_TOOL_CALLING_MODELS):
            return ExecutionMode.NATIVE_TOOLS
        return ExecutionMode.JSON_OUTPUT
```

### Model Compatibility Check

```python
def check_compatibility(self, tool: Tool, mode: str) -> CompatibilityResult:
    rating = tool.rating
    
    if rating >= 7:
        return CompatibilityResult(compatible=True, warning=None)
    elif rating >= 4:
        return CompatibilityResult(
            compatible=True,
            warning=f"Tool rated {rating}/10 - may miss-action"
        )
    else:
        return CompatibilityResult(
            compatible=False,
            warning=f"Tool rated {rating}/10 - not recommended"
        )
```

---

## Pro Mode: Install Skill Flow

```
User: "I want to install new skill"
     ↓
Model responds:
{"action": "install", "name": "web_search", "hint": "..."}
     ↓
Cloud escalation:
• Reads tool documentation
• Checks user models
• Analyzes complexity
• Returns rating
     ↓
Tool installed
     ↓
User sees: "New tool! Rating: 7/10"
```

---

## Tool Sources

| Source | Description | Access |
|--------|-------------|--------|
| **Core** | Built-in: dm, post, reply | Always available |
| **Clawhub** | User-made tools | User installs |
| **CVMI** | Nostr marketplace | Browse + purchase |

---

## Config Structure

```python
DEFAULT_CONFIG = {
    "llm": {
        "model_dum": "granite4:350m",
        "model_agent": "deepseek-coder-v2:16b",
        "model_pro": "deepseek-coder-v2:16b",
    },

    "pro": {
        "routing_local": True,
        "routing_cvmi": False,
        "routing_cloud": False,
    },

    "clawhub": {
        "tools_dir": "~/.dumclaw/tools",
    },

    "tools": {
        "installed": [],      # Installed tool IDs
        "activated": {},      # {tool_id: ["dum", "agent", "pro"]}
    },
}
```

---

## Implementation Phases

### Phase 1: Core Actions (Dum Mode)

```python
# runtime/core_actions.py

CORE_ACTIONS = ["dm", "post", "reply"]

class DumOutputParser:
    """Parse JSON from Dum mode model."""
    
    def parse(self, text: str) -> dict | None:
        """Extract action JSON from model output."""
        import json
        import re
        
        # Try direct JSON
        try:
            return json.loads(text.strip())
        except:
            pass
        
        # Try markdown code block
        match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except:
                pass
        
        return None
    
    def validate(self, data: dict) -> tuple[bool, str | None]:
        """Validate action data."""
        if "action" not in data:
            return False, "Missing action"
        
        if data["action"] not in CORE_ACTIONS:
            return False, f"Unknown action: {data['action']}"
        
        return True, None
```

### Phase 2: Agent Mode (Native Tools)

```python
# Standard tool calling with full descriptions
TOOL_DEFINITIONS = {
    "dm": {
        "description": "Send a direct message via Nostr",
        "parameters": {...},
    },
    # Full descriptions for capable models
}
```

### Phase 3: Tool Discovery

```python
# runtime/tool_discovery.py

class ToolDiscovery:
    def discover_activated(self, mode: str) -> list[Tool]:
        """Get tools activated for a mode."""
        activations = self.config.get("tools.activated", {})
        return [
            self._get_tool(tid)
            for tid, modes in activations.items()
            if mode in modes
        ]
    
    def get_dum_actions(self) -> list[str]:
        """Get minimal actions for Dum mode."""
        return CORE_ACTIONS
```

### Phase 4: Installation + Rating

```python
# runtime/tool_installer.py

class ToolInstaller:
    async def install(self, tool_name: str, source: str) -> ToolRating:
        """Install tool via cloud analysis."""
        # Cloud analyzes + returns rating
        response = await self._cloud_analyze(tool_name, source)
        
        return ToolRating(
            rating=response["rating"],
            complexity=response["complexity"],
            estimated_calls=response["estimated_calls"],
            miss_action_chance=response["miss_action_chance"],
        )
```

---

## File Changes Summary

| File | Action | Purpose |
|------|--------|---------|
| `runtime/core_actions.py` | CREATE | CORE_ACTIONS = ["dm", "post", "reply"] |
| `runtime/parsers/dum_parser.py` | CREATE | JSON parsing for Dum mode |
| `runtime/tool_discovery.py` | CREATE | Tool discovery + activation |
| `runtime/tool_installer.py` | CREATE | Cloud install + rating |
| `runtime/execution_router.py` | CREATE | Route based on model |
| `runtime/agent.py` | MODIFY | Integrate tool system |
| `skills/base.py` | MODIFY | Add ToolRating |
| `config/__init__.py` | MODIFY | Add tools config |

---

## Testing Checklist

- [ ] Dum mode: Action names only → 70-80% success
- [ ] Dum mode: Model extracts params correctly
- [ ] Dum mode: Two-cycle works (execute → Gerald speaks)
- [ ] Agent mode: Full tool descriptions work
- [ ] Pro mode: Install flow works
- [ ] Tool rating shown to user
- [ ] User can activate tools for modes
- [ ] Compatibility warnings shown
- [ ] Model switches execution mode automatically

---

## Research References

| Source | Key Insight |
|--------|-------------|
| MCPMark | Tool selection is #1 failure (47-68%) |
| MCP Atlas | Small models fail more on complex tasks |
| LobeHub Skills | Community ratings + voting system |
| User Testing | Minimal info = 70-80% success |

---

## Summary: The Dumclaw Way

```
┌─────────────────────────────────────────────────────────────┐
│ "WHAT CAN MY OLD DEVICE DO?"                                │
│                                                              │
│ Small model (1b)?                                           │
│     ↓                                                        │
│ Minimal actions: dm, post, reply                            │
│     ↓                                                        │
│ Model figures out params                                    │
│     ↓                                                        │
│ 70-80% success rate                                        │
│                                                              │
│ User knows limits → keeps tasks simple                      │
└─────────────────────────────────────────────────────────────┘
```
