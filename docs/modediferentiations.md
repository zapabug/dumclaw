# Mode Differentiation Plan

> **Philosophy**: "LLM is interface. Memory is intelligence."

---

## The Real Mode Differentiation

| Mode | Hardware | Model | Purpose |
|------|---------|-------|---------|
| **Dum** | Old/dying devices | Small (350m-1b) | Make old hardware alive, store memories, general assist, code companion with embedding |
| **Agent** | Modern hardware | 7b+ with tools | Full local capability, CVMI/MCP integration |
| **Pro** | Any | Cloud + optimization | Token savings, prompt restructuring, data selection before submission |

---

## Core Philosophy

```
Dum:    Dum down tasks to achieve success
Agent:  best localmodel available  + native tools  
Pro:    Token optimization + smart routing
```
**tasks my require several llm tasks**
---

## Dum Mode: Make Old Hardware Alive

```
Old laptop (2GB RAM, 2015) + Dumclaw + granite4:350m
     ↓
Gerald is born
     ↓
Can: store memories, answer questions, assist daily, code with embeddings
     ↓
Gerald grows with hardware upgrades
```

### Dum Mode Principles

1. **Simplicity for success** - Tasks dumbed down to work on 350m-1b models
2. **Gerald has a voice** - Persona-driven responses, not "tool calls"
3. **Hint-driven** - Model doesn't know "send_dm skill", just knows: 
   ```
   "{choose one} "send message/dm" "send message to {user}" "reply"
   **ll1 choses intent and action and sets up for nest llm task**
   "I am Gerald. User wants to DM X. Write it in my voice."
   ```
 llm 1 action, 2 Gerald responds in voice

### Dum Mode Skills Are Expressions

```
send_dm:    "user wants to DM contact X" → Gerald writes DM in voice
post_note:  "user wants to post publicly" → Gerald writes note in voice
reply:      "user wants to reply to this" → Gerald writes reply in voice
```

The LLM doesn't know "skills" - it just knows context + Gerald's persona.

### Execution

- Small model (granite4:350m) handles generation
- Execution is implicit in the generation
- Fast, lightweight, works on dying hardware

---

## Agent Mode: Full Local Power

```
Modern hardware (8GB+ RAM) + Agent mode
     ↓
Full state of the art model + tools
     ↓
Can: complex reasoning, tool calling, CVMI, MCP integration
     ↓
User has control over what runs locally
```

### Agent Mode Principles

1. **Modern hardware target** - 7b+ models with native tool calling
2. **Full capability** - Native tools, CVMI, MCP when available
3. **Execute when helpful** - Model decides when to use tools
4. **ContextVM ready** - Connect to remote MCP servers via Nostr

### Agent Mode Skills Are Tools

```
memory_search: Native tool call → Vector search → Return results
send_dm:       Native tool call → Encrypt → Send via Nostr
web_search:    Native tool call → Query → Return results
```

The LLM knows it has tools and uses them appropriately.

---

## Pro Mode: Token Optimization

```
Any hardware + Pro mode
     ↓
Gerald analyzes intent
     ↓
Presents plan to user for approval
     ↓
Only necessary data submitted to cloud/external
     ↓
Save tokens, optimize prompts, smart routing
```

### Pro Mode Principles

1. **Format expert** - Analyzes user intent, presents plan
2. **User approval** - Waits for user to agree before executing
3. **Data selection** - Decides what data is needed for submission
4. **Smart routing** - Local vs CVMI vs Cloud based on task

### Pro Mode Flow

```
User: "Research Portland restaurants for my trip"
     ↓
Gerald analyzes: "This needs web search + memory of trip context"
     ↓
Gerald presents: "I'll search web for Portland restaurants and check your memories about this trip. Proceed?"
     ↓
User approves
     ↓
Gerald routes: web_search → CVMI, memory_search → local
     ↓
Returns combined results
```

---

## Skill Scope Examples

| Skill | Dum | Agent | Pro | Notes |
|-------|-----|-------|-----|-------|
| `send_dm` | ✅ Expression | ✅ Tool | ✅ Refine | Gerald writes in voice |
| `post_note` | ✅ Expression | ✅ Tool | ✅ Refine | Gerald writes publicly |
| `reply` | ✅ Expression | ✅ Tool | ✅ Refine | Gerald replies in voice |
| `memory_search` | ❌ | ✅ Tool | ✅ Refine | Admin only |
| `memory_store` | ❌ | ✅ Tool | ✅ Refine | Admin only |
| `web_search` | ❌ | ✅ Tool | ✅ Refine | CVMI or cloud |
| `code_execution` | ❌ | ✅ Tool | ✅ Refine | CVMI only |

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
2. **No Dum mode persona system** - Gerald needs voice/hint context
3. **No Pro mode intent refinement** - No "present plan to user" flow
4. **No CVMI integration** - Can't connect to remote MCP servers

---

## Implementation Plan

### Phase 1: Mode-Aware Tool Filtering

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
    expression_mode: bool = False  # True for Dum mode expressions

class BaseSkill(ABC):
    @property
    def scope(self) -> SkillScope:
        return SkillScope()

    @property
    def admin_only(self) -> bool:
        return self._admin_only
```

#### 1.2 Mode-Specific Skills

```python
class DMSkill(BaseSkill):
    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"dum", "agent", "pro"}, expression_mode=True)

class MemorySearchSkill(BaseSkill):
    _admin_only = True

    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"agent", "pro"}, requires_confirmation=True)

class WebSearchSkill(BaseSkill):
    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"agent", "pro"})
```

#### 1.3 Registry Filtering (`skills/__init__.py`)

```python
def get_skills_for_mode(mode: str, expression_only: bool = False) -> list[BaseSkill]:
    """Get skills for a specific mode."""
    skills = []
    for skill in SKILLS_REGISTRY.values():
        if mode not in skill.scope.modes:
            continue
        if not skill.scope.user_enabled:
            continue
        if expression_only and not skill.scope.expression_mode:
            continue
        skills.append(skill)
    return skills
```

---

### Phase 2: Dum Mode - Gerald's Voice

#### 2.1 Persona System (`runtime/persona.py`)

```python
from dataclasses import dataclass

@dataclass
class GeraldPersona:
    name: str = "Gerald"
    voice: str = "grumpy"  # grumpy, friendly, sarcastic, etc
    style: str = "casual"  # casual, formal, etc

    def get_hint(self, context: str) -> str:
        """Generate hint for model about who Gerald is."""
        return f"""You are {self.name}, a {self.voice} AI assistant.
Your style is {self.style}.

Current context: {context}

Respond as {self.name} would - in your voice, with your personality."""

class PersonaManager:
    def __init__(self, config: Config):
        self.config = config
        self._persona = None

    @property
    def gerald(self) -> GeraldPersona:
        if self._persona is None:
            self._persona = GeraldPersona(
                name=self.config.get("agent.name", "Gerald"),
                voice=self.config.get("agent.persona", "grumpy"),
                style=self.config.get("agent.style", "casual"),
            )
        return self._persona

    def get_dum_hint(self, intent: str, context: str) -> str:
        """Generate hint for Dum mode expression."""
        return f"""{self.gerald.get_hint(context)}

User wants to: {intent}

Express this as {self.gerald.name} would - in your voice, not as "calling a tool"."""
```

#### 2.2 Dum Mode Agent (`runtime/agent.py`)

```python
class DumclawAgent:
    def __init__(self, config: Config, ...):
        self.persona = PersonaManager(config)

    async def chat_dum(self, message: str) -> str:
        """Dum mode: Gerald responds in voice."""
        mode = self.config.get("llm.tier", "dum")
        if mode != "dum":
            return await self.chat_agent(message)

        # Get Dum-specific skills (expressions only)
        expressions = get_skills_for_mode("dum", expression_only=True)

        # Build hint context
        intent_hint = self.persona.get_dum_hint(message, self._get_context())

        messages = [
            {"role": "system", "content": intent_hint},
            {"role": "user", "content": message},
        ]

        # For Dum mode, model generates in Gerald's voice
        # No explicit tool calling - expressions are implicit
        response = await self.llm_client.chat(
            model=self.config.get("llm.model_dum", "granite4:350m"),
            messages=messages,
        )

        # Check if response indicates an action to execute
        action = self._parse_expression_action(response.content, expressions)
        if action:
            result = await execute_skill(action.name, **action.args)
            # Return result in Gerald's voice
            return self._voice_response(result.message)

        return response.content

    def _voice_response(self, text: str) -> str:
        """Format response as Gerald would say it."""
        return text  # Or apply persona transformation
```

---

### Phase 3: Agent Mode - Native Tools

#### 3.1 Agent Mode Agent

```python
async def chat_agent(self, message: str) -> str:
    """Agent mode: Full tool calling."""
    mode = self.config.get("llm.tier", "agent")

    # Get Agent-specific tools
    tools = get_tools_functions_for_mode("agent")

    # Standard tool loop
    return await self._tool_loop(message, tools, model=self.config.get("llm.model_agent"))
```

---

### Phase 4: Pro Mode - Intent Refinement

#### 4.1 Pro Session (`runtime/pro_session.py`)

```python
@dataclass
class IntentPlan:
    intent: str
    expressions: list[str]  # What will be expressed
    tools_needed: list[str]  # What tools will be used
    routing: dict[str, str]  # skill -> target (local/cvmi/cloud)
    confirmation_needed: bool

class ProSession:
    """Pro mode: Analyze intent, present plan, wait for approval."""

    def __init__(self, config: Config, router: "ProRouter"):
        self.config = config
        self.router = router

    async def analyze_and_present(self, message: str) -> IntentPlan:
        """Analyze user intent and create execution plan."""
        # Use Pro model to analyze intent
        analysis = await self._analyze_intent(message)

        # Create plan
        plan = IntentPlan(
            intent=message,
            expressions=analysis.get("expressions", []),
            tools_needed=analysis.get("tools", []),
            routing=self._determine_routing(analysis),
            confirmation_needed=analysis.get("needs_confirmation", False),
        )

        return plan

    async def _analyze_intent(self, message: str) -> dict:
        """Pro model analyzes what needs to happen."""
        prompt = f"""Analyze this user request and determine:
1. What actions/expressions are needed
2. What tools will be used
3. If confirmation is needed for sensitive actions
4. Suggested routing (local/cvmi/cloud)

User request: {message}"""

        response = await self.llm_client.chat(
            model=self.config.get("llm.model_pro"),
            messages=[{"role": "user", "content": prompt}],
        )

        return self._parse_analysis(response.content)

    async def execute_approved(self, plan: IntentPlan) -> list[SkillResult]:
        """Execute plan after user approval."""
        results = []

        for expression in plan.expressions:
            result = await self.router.execute_local(expression)
            results.append(result)

        for tool in plan.tools_needed:
            target = plan.routing.get(tool, "local")
            result = await self.router.execute(tool, target)
            results.append(result)

        return results
```

---

### Phase 5: CVMI Integration

#### 5.1 Pro Router (`runtime/pro_router.py`)

```python
class RoutingTarget(Enum):
    LOCAL = "local"
    CVMI = "cvmi"
    CLOUD = "cloud"

class ProRouter:
    def __init__(self, config: Config):
        self.config = config
        self._cvmi_client = None

    def get_routing(self, skill_name: str) -> RoutingTarget:
        """Determine routing based on skill and config."""
        # Check config preferences
        if skill_name in self._get_local_skills():
            return RoutingTarget.LOCAL
        if skill_name in self._get_cvmi_skills():
            if self.config.get("pro.routing_cvmi", False):
                return RoutingTarget.CVMI
        if skill_name in self._get_cloud_skills():
            if self.config.get("pro.routing_cloud", False):
                return RoutingTarget.CLOUD

        return RoutingTarget.LOCAL

    async def execute(self, skill_name: str, args: dict, target: RoutingTarget) -> SkillResult:
        match target:
            case RoutingTarget.LOCAL:
                return await execute_skill(skill_name, **args)
            case RoutingTarget.CVMI:
                return await self._execute_cvmi(skill_name, args)
            case RoutingTarget.CLOUD:
                return await self._execute_cloud(skill_name, args)
```

#### 5.2 CVMI Client (`network/cvmi_client.py`)

```python
class CVMIClient:
    """Connect to remote CVMI servers via Nostr."""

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

---

## Config Additions

```python
DEFAULT_CONFIG = {
    # ... existing ...

    "agent": {
        "name": "Gerald",
        "persona": "grumpy",  # grumpy, friendly, sarcastic
        "style": "casual",    # casual, formal
    },

    "llm": {
        "model_dum": "granite4:350m",
        "model_agent": "deepseek-coder-v2:16b",
        "model_pro": "deepseek-coder-v2:16b",
    },

    "pro": {
        "routing_local": True,
        "routing_cvmi": False,
        "routing_cloud": False,
        "cvmi_servers": [],
        "announce_server": False,
        "require_confirmation": True,
    },
}
```

---

## File Changes Summary

| File | Action | Purpose |
|------|--------|---------|
| `skills/base.py` | MODIFY | Add `SkillScope`, `expression_mode` |
| `skills/__init__.py` | MODIFY | Add `get_skills_for_mode(mode, expression_only)` |
| `runtime/persona.py` | CREATE | Gerald's voice/persona system |
| `runtime/agent.py` | MODIFY | Add `chat_dum()`, `chat_agent()`, mode routing |
| `runtime/pro_session.py` | CREATE | Pro mode intent refinement |
| `runtime/pro_router.py` | CREATE | Pro mode routing logic |
| `network/cvmi_client.py` | CREATE | CVMI client for remote MCP |
| `config/__init__.py` | MODIFY | Add `pro` config, persona settings |

---

## Testing Checklist

- [ ] Dum mode: Gerald responds in voice, not "using tool"
- [ ] Dum mode: Expression skills work (send_dm, post_note, reply)
- [ ] Agent mode: Native tool calling works
- [ ] Agent mode: CVMI connection works
- [ ] Pro mode: Analyzes intent and presents plan
- [ ] Pro mode: User approval before execution
- [ ] Pro mode: Smart routing (local/CVMI/cloud)
- [ ] Gerald has personality across all modes
