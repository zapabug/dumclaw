# Mode Differentiation Plan

> **Philosophy**: "LLM is interface. Memory is intelligence."

---

## Core Problem

Small models (1b-3b) fail when shown full skill scope (10+ skills with descriptions).
Context injection overwhelms the model and reduces success rate.

**Key Finding**: Less info = better. Models achieve 70-80% success with minimal approach.

---

## Core Philosophy

```
Goal: KILL ALL CONTEXT INJECTION

Old approach:  User → Model → "here are all 10 skills" → model picks → model does thing
New approach:  User → [RETRIEVE top 3-4 skills] → Model → "dm, post, reply" → model does thing
```

---

## Mode Overview

| Mode | Hardware | Model | Purpose |
|------|---------|-------|---------|
| **Dum** | Old/dying devices | Small (350m-3b) | Minimal context, Gerald's voice |
| **Agent** | Modern hardware | 7b+ with tools | Full local capability, native tool calling |
| **Pro** | Any | Any | Smart routing based on config |

---

## PREQUEL: Minimal Skill Presentation Layer

**This must come first** - everything else depends on reducing context.

### Core Principle

```
User message
    ↓
[RETRIEVE top 3-4 skills by semantic OR keyword]
    ↓
Model sees only relevant skills (minimal format)
    ↓
Model executes or asks for clarification
    ↓
Gerald speaks (final response only)
```

### Minimal Skill Format

```python
# Old (Agent mode full)
[{"name": "send_dm", "description": "Send encrypted DM..."}]

# New (all modes, minimal)
["dm", "post", "reply"]
```

With 2-3 word descriptions if needed:

```python
{
    "dm": "send encrypted message",
    "post": "post public note", 
    "reply": "reply to incoming dm"
}
```

### Skill List

| Action | Description |
|--------|-------------|
| `dm` | Send encrypted DM to contact |
| `post` | Post public note to Nostr |
| `reply` | Reply to incoming DM |

### Retrieval Logic

```python
def retrieve_skills(message: str, all_skills: list, use_semantic: bool = True) -> list[dict]:
    """Get top 3-4 skills relevant to user message."""
    
    # Method 1: Semantic (if embeddings available)
    if use_semantic:
        try:
            scores = embed_and_score(message, all_skills)
            return top_k(scores, k=3)
        except ImportError:
            pass
    
    # Method 2: Keyword fallback
    keywords = extract_keywords(message)
    scores = keyword_score(message, keywords, all_skills)
    return top_k(scores, k=3)
```

### Clarification Flow

**Model asks for help mid-conversation WITHOUT Gerald persona.**

```
User: "send dm to aale hes late"
    ↓
[RETRIEVE] → ["dm", "post", "reply"]
    ↓
Model needs help: "Did you mean alex?"  ← Plain question, NO Gerald
    ↓
User: "yes"
    ↓
Execute skill → result
    ↓
Gerald speaks: "Done. Alex got the message."
```

### Gerald Voice Rules

| Situation | Gerald Voice? |
|-----------|---------------|
| Final response to user | YES |
| Regular questions/answers | YES |
| Mid-stage LLM clarification | NO |

### Config Additions

```toml
[skills]
minimal_presentation = true  # user toggleable
semantic_retrieval = true     # false = keyword only
max_skills_shown = 3
```

---

## Phase 1: Skill Scope System

### SkillScope Dataclass (`skills/base.py`)

```python
from dataclasses import dataclass, field
from typing import Set

@dataclass
class SkillScope:
    """Defines which modes can access a skill."""
    modes: Set[str] = field(default_factory=lambda: {"dum", "agent", "pro"})
    user_enabled: bool = True
    requires_confirmation: bool = False
    expression_mode: bool = False  # Dum mode: model outputs JSON

class BaseSkill(ABC):
    @property
    def scope(self) -> SkillScope:
        return SkillScope()

    @property
    def admin_only(self) -> bool:
        return self._admin_only
```

### Example Skill Scopes

```python
class DMSkill(BaseSkill):
    @property
    def scope(self) -> SkillScope:
        return SkillScope(
            modes={"dum", "agent", "pro"},
            expression_mode=True
        )

class MemorySearchSkill(BaseSkill):
    _admin_only = True

    @property
    def scope(self) -> SkillScope:
        return SkillScope(
            modes={"agent", "pro"},
            requires_confirmation=True
        )

class WebSearchSkill(BaseSkill):
    @property
    def scope(self) -> SkillScope:
        return SkillScope(modes={"agent", "pro"})
```

### Registry Filtering (`skills/__init__.py`)

```python
def get_skills_for_mode(mode: str) -> list[BaseSkill]:
    """Get skills available for a specific mode."""
    return [
        skill for skill in SKILLS_REGISTRY.values()
        if mode in skill.scope.modes and skill.scope.user_enabled
    ]
```

---

## Phase 2: Dum Mode - Single Execution with Gerald

### Updated Flow

```
User message
    ↓
[RETRIEVE skills: "dm", "post", "reply"]
    ↓
Model sees minimal skills
    ↓
Model outputs JSON: {"action": "dm", "contact": "alice", "message": "hi"}
    ↓
Python parses → Skill executes
    ↓
Gerald speaks: "Done. Alice got the message."
```

### JSON Parser (`runtime/parsers/dum_parser.py`)

```python
import json
import re
from typing import Any

class DumOutputParser:
    """Parse JSON output from Dum mode model."""

    def parse(self, text: str) -> dict[str, Any] | None:
        """Extract JSON from model output."""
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

    def validate(self, data: dict) -> tuple[bool, str | None]:
        """Validate parsed action has required fields."""
        if "action" not in data:
            return False, "Missing 'action' field"
        
        action = data["action"]
        
        if action == "dm":
            if "message" not in data:
                return False, "dm requires 'message'"
        elif action == "post":
            if "content" not in data:
                return False, "post requires 'content'"
        
        return True, None
```

### Dum Mode Agent Method (`runtime/agent.py`)

```python
class DumclawAgent:
    def __init__(self, config: Config, ...):
        self.config = config
        self.parser = DumOutputParser()
        self.skill_retriever = SkillRetriever()

    async def chat_dum(self, message: str) -> str:
        """Dum mode: Minimal context, Gerald's voice."""
        
        # PREQUEL: Retrieve relevant skills (3-4 max)
        skills = self.skill_retriever.get_skills(message)
        skills_hint = ", ".join([f'"{s}"' for s in skills])
        
        system_hint = f"""Available actions: {skills_hint}

Respond with JSON only if taking action. Otherwise respond normally."""
        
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
            valid, error = self.parser.validate(action_data)
            if valid:
                action = action_data.pop("action")
                result = await execute_skill(action, **action_data)
                
                # Gerald speaks
                return await self._gerald_response(result, action)
            else:
                # Ask for clarification (plain, not Gerald)
                return f"Error: {error}. Please try again."
        
        # No JSON - model responded in Gerald voice
        return response.content

    async def _gerald_response(self, result: SkillResult, action: str) -> str:
        """Gerald speaks (final response)."""
        name = self.config.get("agent.name", "Gerald")
        persona = self.config.get("agent.persona", "grumpy")
        
        system_hint = f"""You are {name}, a {persona} AI assistant.

'{action}' completed. Result: {result.message}

Respond briefly in your voice."""
        
        messages = [
            {"role": "system", "content": system_hint},
            {"role": "user", "content": "Acknowledge the result."},
        ]
        
        response = await self.llm_client.chat(
            model=self.config.get("llm.model_dum"),
            messages=messages,
        )
        
        return response.content
```

---

## Phase 3: Skill Retrieval Implementation

### Skill Retriever (`runtime/skill_retriever.py`)

```python
from typing import Protocol

class Embedder(Protocol):
    """Protocol for embedding models."""
    def embed(self, text: str) -> list[float]: ...

class SkillRetriever:
    """Retrieve relevant skills for user message."""
    
    SKILL_DEFINITIONS = [
        {"name": "dm", "description": "send encrypted message", "keywords": ["dm", "send", "message", "to"]},
        {"name": "post", "description": "post public note", "keywords": ["post", "note", "public"]},
        {"name": "reply", "description": "reply to incoming dm", "keywords": ["reply", "respond", "back"]},
    ]
    
    def __init__(self, embedder: Embedder | None = None):
        self.embedder = embedder
        self.config = Config.load()
    
    def get_skills(self, message: str) -> list[str]:
        """Get top 3-4 relevant skills for message."""
        
        if self._use_semantic() and self.embedder:
            return self._semantic_retrieve(message)
        return self._keyword_retrieve(message)
    
    def _use_semantic(self) -> bool:
        return self.config.get("skills.semantic_retrieval", True)
    
    def _semantic_retrieve(self, message: str) -> list[str]:
        """Semantic retrieval using embeddings."""
        message_emb = self.embedder.embed(message)
        
        scores = []
        for skill in self.SKILL_DEFINITIONS:
            skill_emb = self.embedder.embed(skill["description"])
            score = cosine_similarity(message_emb, skill_emb)
            scores.append((skill["name"], score))
        
        scores.sort(key=lambda x: x[1], reverse=True)
        return [name for name, _ in scores[:3]]
    
    def _keyword_retrieve(self, message: str) -> list[str]:
        """Keyword-based retrieval (fallback)."""
        message_lower = message.lower()
        
        scores = []
        for skill in self.SKILL_DEFINITIONS:
            score = sum(1 for kw in skill["keywords"] if kw in message_lower)
            scores.append((skill["name"], score))
        
        # Always include all skills for now (minimally)
        return [s["name"] for s in self.SKILL_DEFINITIONS[:3]]
```

---

## Phase 4: Mode Routing

### Updated Chat Method (`runtime/agent.py`)

```python
async def chat(
    self,
    message: str,
    use_tools: bool = True,
    max_tool_calls: int = 5,
) -> str:
    """Route to appropriate mode handler."""
    mode = self.config.get("llm.tier", "dum")
    
    if mode == "dum":
        return await self.chat_dum(message)
    elif mode == "agent":
        return await self.chat_agent(message, max_tool_calls)
    elif mode == "pro":
        return await self.chat_pro(message)
    
    # Default to agent mode
    return await self.chat_agent(message, max_tool_calls)

async def chat_agent(self, message: str, max_tool_calls: int) -> str:
    """Agent mode: Native tool calling with minimal skill presentation."""
    tools = self.skill_retriever.get_tools_for_llm(message)
    return await self._tool_loop(message, tools, max_tool_calls)

async def chat_pro(self, message: str) -> str:
    """Pro mode: Route based on config, may use CVMI later."""
    return await self.chat_agent(message, max_tool_calls=3)

def get_tools_for_mode(self, mode: str) -> list[Any]:
    """Get tools filtered by mode."""
    self._ensure_skills_initialized()
    return get_skills_for_mode(mode)
```

---

## Config Additions

```toml
[llm]
model = "granite4:1b"
model_dum = "granite4:350m"
model_agent = "deepseek-coder-v2:16b"
model_pro = "deepseek-coder-v2:16b"
tier = "dum"

[skills]
minimal_presentation = true
semantic_retrieval = true
max_skills_shown = 3
```

---

## File Changes Summary

| Phase | File | Action | Purpose |
|-------|------|--------|---------|
| PREQUEL | `runtime/skill_retriever.py` | CREATE | Skill retrieval (semantic + keyword) |
| PREQUEL | `runtime/agent.py` | MODIFY | Integrate SkillRetriever |
| 1 | `skills/base.py` | MODIFY | Add `SkillScope` dataclass |
| 1 | `skills/__init__.py` | MODIFY | Add `get_skills_for_mode()` |
| 2 | `runtime/parsers/dum_parser.py` | CREATE | JSON parsing for Dum mode |
| 3 | `runtime/agent.py` | MODIFY | Add `chat_dum()`, `_gerald_response()` |

---

## Testing Checklist

- [ ] Skill retriever returns 3-4 relevant skills
- [ ] Semantic retrieval works (with embedder)
- [ ] Keyword fallback works (no embedder)
- [ ] Model sees minimal skills: `["dm", "post", "reply"]`
- [ ] Model asks for clarification (plain, not Gerald)
- [ ] Dum mode: Model outputs valid JSON
- [ ] Dum mode: Python parses JSON correctly
- [ ] Dum mode: Skill executes after parse
- [ ] Dum mode: Gerald responds in voice
- [ ] Agent mode: Native tool calling works
- [ ] Mode switching works correctly

---

## Implementation Order

1. **Prequel**: Create `skill_retriever.py` with keyword fallback
2. **Prequel**: Integrate into `agent.py`
3. **Phase 1**: Add `SkillScope` to skills system
4. **Phase 2**: Add JSON parser and Dum mode method
5. **Phase 3**: Enhance with semantic retrieval (optional)
6. **Phase 4**: Mode routing and config

---

## Future Work

- **Contact resolution**: Get contacts from Nostr follow list (admin npub)
- **CVMI routing**: Pro mode smart routing to CVMI/cloud
- **Skill rating system**: Rate skills by model compatibility
