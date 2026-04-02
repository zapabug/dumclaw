# Mode Differentiation + Tool System Plan
> **Philosophy**: "LLM is interface. Memory is intelligence."
> **Core Principle**: Dumclaw is completely modular - skills/tools are discovered, not hardcoded.
---
## Architecture Overview
```
┌─────────────────────────────────────────────────────────────┐
│                    DUMCLAW CORE                               │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    │
│  │  Dum Mode   │    │ Agent Mode  │    │  Pro Mode   │    │
│  │   (JSON)    │    │   (Tools)   │    │  (Routing)  │    │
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
│         ▼                   ▼                   ▼          │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐     │
│  │    Core     │    │   Clawhub   │    │    CVMI     │     │
│  │   Skills    │    │  (User)     │    │ (Marketplace│     │
│  │ (Built-in)  │    │             │    │  via Nostr)│     │
│  └─────────────┘    └─────────────┘    └─────────────┘     │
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
• Tool router detects model capability
Mode determines routing, not tool availability:
• Dum: JSON output parsing (for models without native tools)
• Agent: Native tool calling (for capable models)
• Pro: Smart routing (Local/CVMI/Cloud)
```
---
## Tool Sources
| Source | Description | Access |
|--------|-------------|--------|
| **Core Skills** | Built-in skills (send_dm, post_note, etc.) | Always available |
| **Clawhub** | User-made skills | User installs via filesystem |
| **CVMI** | Nostr MCP marketplace | Browse + purchase via Nostr |
---
## Tool Router
The router handles:
1. **Capability detection** - What can this model do?
2. **Execution routing** - How to execute (based on model capability)
### Capability Detection
```
Model supports native tools?
    ├── YES → Native tool calling
    └── NO  → JSON output parsing
```
```python
class ExecutionRouter:
    KNOWN_TOOL_CALLING_MODELS = {
        "qwen", "qwen2", "qwen3", "qwen3.5",
        "llama3", "llama3.1", "llama3.2", "llama3.3",
        "granite4", "mistral", "gemma2",
    }
    
    def detect_mode(self, model: str) -> ExecutionMode:
        model_lower = model.lower()
        if any(m in model_lower for m in self.KNOWN_TOOL_CALLING_MODELS):
            return ExecutionMode.NATIVE_TOOLS
        return ExecutionMode.JSON_OUTPUT
```
---
## Phase 1: Tool Discovery System
### ToolDiscovery (`runtime/tool_discovery.py`)
```python
from dataclasses import dataclass
from typing import Protocol
class Tool(Protocol):
    name: str
    description: str
    execute: callable
@dataclass
class ToolSource:
    name: str  # "core", "clawhub", "cvmi"
    tools: list[Tool]
class ToolDiscovery:
    """Discover tools from all sources."""
    
    def __init__(self, config: Config):
        self.config = config
        self._cvmi_client = None
    
    def discover(self) -> list[Tool]:
        """Discover tools from all sources."""
        tools = []
        
        # Core skills (always)
        tools.extend(self._load_core_skills())
        
        # Clawhub (user skills)
        tools.extend(self._load_clawhub_tools())
        
        # CVMI (if connected)
        if self._cvmi_connected:
            tools.extend(self._load_cvmi_tools())
        
        return tools
    
    def _load_core_skills(self) -> list[Tool]:
        """Load built-in skills from skills/ registry."""
        # From SKILLS_REGISTRY
        pass
    
    def _load_clawhub_tools(self) -> list[Tool]:
        """Load user-made skills from ~/.dumclaw/tools/"""
        pass
    
    def _load_cvmi_tools(self) -> list[Tool]:
        """Load tools from CVMI connection."""
        pass
    
    def install_tool(self, source: str, tool_id: str):
        """Install a tool from Clawhub or CVMI."""
        if source == "clawhub":
            self._install_clawhub_tool(tool_id)
        elif source == "cvmi":
            self._install_cvmi_tool(tool_id)
```
---
## Phase 2: Execution Router
### ExecutionRouter (`runtime/execution_router.py`)
```python
class ExecutionMode(Enum):
    NATIVE_TOOLS = "native_tools"  # Model calls tools directly
    JSON_OUTPUT = "json_output"    # Model outputs JSON, Python parses
class ExecutionRouter:
    """Route execution based on model capability."""
    
    KNOWN_TOOL_CALLING_MODELS = {
        "qwen", "qwen2", "qwen3", "qwen3.5",
        "llama3", "llama3.1", "llama3.2", "llama3.3",
        "granite4", "mistral", "gemma2",
    }
    
    def detect_mode(self, model: str) -> ExecutionMode:
        """Detect execution mode based on model."""
        model_lower = model.lower()
        
        if any(m in model_lower for m in self.KNOWN_TOOL_CALLING_MODELS):
            return ExecutionMode.NATIVE_TOOLS
        
        return ExecutionMode.JSON_OUTPUT
    
    async def execute(
        self,
        task: str,
        model: str,
        tools: list[Tool],
    ) -> str:
        """Execute task with appropriate mode."""
        mode = self.detect_mode(model)
        
        if mode == ExecutionMode.NATIVE_TOOLS:
            return await self._execute_native(task, model, tools)
        else:
            return await self._execute_json(task, model, tools)
    
    async def _execute_native(self, task: str, model: str, tools: list[Tool]) -> str:
        """Use native tool calling."""
        # Standard tool loop
        pass
    
    async def _execute_json(self, task: str, model: str, tools: list[Tool]) -> str:
        """Use JSON output parsing (Dum mode)."""
        # Two-cycle: JSON → parse → execute → voice
        pass
```
---
## Phase 3: Dum Mode - Two-Cycle (Tool Router Context)
### Flow with Tool Router
```
┌─────────────────────────────────────────────────────────────┐
│ TOOL ROUTER                                                  │
│                                                              │
│ Task: "Send DM to Alice"                                    │
│ Model: granite4:350m                                        │
│     ↓                                                        │
│ Detect: JSON_OUTPUT mode (no native tools)                   │
│     ↓                                                        │
│ Available tools: send_dm, post_note (discovered)           │
│     ↓                                                        │
│ Build prompt with available actions                          │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│ CYCLE 1                                                      │
│                                                              │
│ Model outputs: {"action": "send_dm", "contact": "alice",   │
│                 "message": "Hello!"}                         │
│     ↓                                                        │
│ Router parses JSON                                           │
│     ↓                                                        │
│ Router executes send_dm tool                                │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│ CYCLE 2                                                      │
│                                                              │
│ Result → Model (with hint: "respond in Gerald's voice")      │
│     ↓                                                        │
│ Model responds as Gerald                                     │
└─────────────────────────────────────────────────────────────┘
```
---
## Phase 4: Tool Sources
### 4.1 Core Skills (Built-in)
```
skills/
├── __init__.py      # SKILLS_REGISTRY
├── base.py          # BaseSkill
├── dm.py            # send_dm, reply_dm
├── nostr.py         # post_note
└── memory.py       # memory_search, memory_store
```
### 4.2 Clawhub (User Skills)
```
~/.dumclaw/tools/
├── manifest.json    # Tool registry
├── weather_tool.py   # User-made skill
└── calculator.py     # User-made skill
```
```python
# manifest.json
{
    "version": "1.0",
    "tools": [
        {
            "name": "weather",
            "source": "clawhub",
            "path": "weather_tool.py",
            "version": "1.0.0"
        }
    ]
}
```
### 4.3 CVMI (Marketplace)
```python
class CVMIConnection:
    """Connect to CVMI marketplace via Nostr."""
    
    async def browse(self) -> list[ToolListing]:
        """Browse available tools."""
        # Via `cvmi use <npub>`
        pass
    
    async def purchase(self, tool_id: str) -> bool:
        """Purchase access (Lightning via CEP-8)."""
        pass
    
    async def install(self, tool_id: str):
        """Install purchased tool locally."""
        pass
```
---
## Phase 5: Agent Integration
### Updated Agent (`runtime/agent.py`)
```python
class DumclawAgent:
    def __init__(self, config: Config, ...):
        self.config = config
        self.tool_discovery = ToolDiscovery(config)
        self.execution_router = ExecutionRouter()
        self.parser = DumOutputParser()
    
    async def chat(self, message: str) -> str:
        """Main chat entry point."""
        # Discover available tools
        tools = self.tool_discovery.discover()
        
        # Get model for this mode
        mode = self.config.get("llm.tier", "dum")
        model = self.config.get(f"llm.model_{mode}")
        
        # Route execution based on model capability
        return await self.execution_router.execute(
            task=message,
            model=model,
            tools=tools,
        )
    
    def install_tool(self, source: str, tool_id: str):
        """Install a new tool from Clawhub or CVMI."""
        self.tool_discovery.install_tool(source, tool_id)
    
    def browse_marketplace(self) -> list[ToolListing]:
        """Browse CVMI marketplace."""
        return self.tool_discovery.browse_cvmi()
```
---
## Phase 6: Config Additions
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
}
```
---
## File Changes Summary
| File | Action | Purpose |
|------|--------|---------|
| `runtime/tool_discovery.py` | CREATE | Discover tools from all sources |
| `runtime/execution_router.py` | CREATE | Route based on model capability |
| `runtime/parsers/dum_parser.py` | CREATE | JSON parsing for Dum mode |
| `runtime/agent.py` | MODIFY | Integrate tool router |
| `skills/base.py` | MODIFY | Add SkillScope |
| `skills/__init__.py` | MODIFY | Add discovery helpers |
---
## Tool Installation Flows
### From Clawhub
```
User: "Install weather tool from Clawhub"
     ↓
Agent checks ~/.dumclaw/tools/manifest.json
     ↓
Loads tool Python file
     ↓
Registers in tool discovery
     ↓
Tool available to all modes
```
### From CVMI
```
User: "Browse CVMI for coding tools"
     ↓
Agent connects to CVMI via Nostr
     ↓
Shows marketplace listings
     ↓
User selects tool
     ↓
Payment via Lightning (CEP-8)
     ↓
Tool downloaded and installed
     ↓
Tool available to all modes
```
---
## Testing Checklist
- [ ] Tool discovery finds core skills
- [ ] Tool discovery finds Clawhub tools
- [ ] Tool discovery finds CVMI tools
- [ ] Execution router detects native tool capability
- [ ] Execution router detects JSON output mode
- [ ] Dum mode: JSON parse + two-cycle works
- [ ] Agent mode: Native tool calling works
- [ ] Tool installation from Clawhub works
- [ ] Tool installation from CVMI works
- [ ] Mode switching works with tool router