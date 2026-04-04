# Ollama Integration Reference

> **Status:** Tool calling implemented. Requires model support (qwen3, llama3.1+, etc.).

---

## Quick Start

```bash
# Install/upgrade
pip install ollama -U

# Ensure Ollama is running
ollama serve

# Pull a model with tool calling support
ollama pull qwen3
# Or: ollama pull llama3.1
```

**Important:** Not all models support tool calling. Known supporters:
- `qwen3` (8b) - recommended ✓
- `qwen2.5` (with tool support)
- `llama3.1`, `llama3.2`
- `mistral-nemo`
- `gemma3`
- `granite4:350m-h` ✓
- `granite4:1b-h` ✓

**NOT working:**
- `qwen3.5` (9b) - says done but doesn't call tools (model bug)

---

## Tool Calling (Function Calling)

### New Approach (2024-2026): Pass Python Functions Directly

```python
from ollama import chat

def get_temperature(city: str) -> str:
    """Get the current temperature for a city"""
    temperatures = {"New York": "22°C", "London": "15°C"}
    return temperatures.get(city, "Unknown")

def add(a: int, b: int) -> int:
    """Add two numbers"""
    return a + b

messages = [{"role": "user", "content": "What's the weather in New York?"}]

# Pass functions directly - Ollama auto-parses them
response = chat(model="qwen3", messages=messages, tools=[get_temperature])

# Check for tool calls
if response.message.tool_calls:
    for call in response.message.tool_calls:
        print(f"Calling: {call.function.name} with {call.function.arguments}")
        # Execute the function
        result = globals()[call.function.name](**call.function.arguments)
        # Add result to messages
        messages.append(response.message)
        messages.append({"role": "tool", "tool_name": call.function.name, "content": str(result)})
    
    # Get final response
    final = chat(model="qwen3", messages=messages, tools=[get_temperature])
    print(final.message.content)
```

### Agent Loop (Multi-turn)

```python
available_functions = {
    'get_temperature': get_temperature,
    'add': add,
}

messages = [{"role": "user", "content": "What's 5+3 and the weather in London?"}]

while True:
    response = chat(model="qwen3", messages=messages, tools=list(available_functions.values()))
    messages.append(response.message)
    
    if response.message.tool_calls:
        for call in response.message.tool_calls:
            fn = available_functions.get(call.function.name)
            if fn:
                result = fn(**call.function.arguments)
                messages.append({"role": "tool", "tool_name": call.function.name, "content": str(result)})
    else:
        break  # No more tools to call

print(messages[-1].message.content)
```

---

## OllamaClient Class

**Location:** `src/dumclaw/llm/ollama.py`

```python
from dumclaw.llm import OllamaClient

client = OllamaClient()

# List available models
models = client.list_models()

# Simple chat
response = client.chat(
    model='qwen3',
    messages=[{'role': 'user', 'content': 'Hello'}]
)

# With system prompt
response = client.chat(
    model='qwen3',
    messages=[
        {'role': 'system', 'content': 'You are a helpful assistant.'},
        {'role': 'user', 'content': 'Hello'}
    ]
)

# With tool calling (pass functions directly)
def my_tool(arg: str) -> str:
    return "result"

response = client.chat(
    model='qwen3',
    messages=[{'role': 'user', 'content': 'Use my_tool'}],
    tools=[my_tool]  # Pass function reference, not dict!
)
```

---

## Dumclaw Skills Integration

### Using get_tools_functions() (Recommended)

Dumclaw provides a helper to get Python functions for all registered skills:

```python
from dumclaw.skills import initialize_skills, get_tools_functions

# Initialize and get tool functions
initialize_skills()
tools = get_tools_functions()  # Returns list of Python functions

# Pass to Ollama
response = chat(model='qwen3', messages=messages, tools=tools)
```

### Agent Tools (LLM sees)

| Tool | Description | Notes |
|------|-------------|-------|
| `send_dm` | Send encrypted DM to Nostr user | User explicitly asks |
| `post_note` | Post a public note to Nostr | User explicitly asks |

### Admin Tools (Hidden from LLM)

These tools are handled by the system or admin-only, not exposed to the agent:

| Tool | Description | Access |
|------|-------------|--------|
| `set_admin_npub` | Set admin npub | First time setup, triggers Amber approval |
| `add_allowed_npub` | Add npub to allowed list | Admin only |
| `remove_allowed_npub` | Remove npub from allowed list | Admin only |
| `list_allowed_npubs` | List all allowed npubs | Admin only |

### System Behaviors (Not Skills)

| Behavior | Description |
|----------|-------------|
| `memory_store` | Auto-save conversation after 5 mins idle |
| `memory_search` | Retrieve context for current conversation |
| `reply_dm` | Web UI handles in DM context |

### Skill Parameters

```python
# send_dm
def send_dm(recipient: str, message: str) -> str:
    """Send encrypted DM to Nostr user"""

# reply_dm
def reply_dm(message: str, recipient: str = None) -> str:
    """Reply to a received DM. If no recipient, replies to sender."""

# post_note
def post_note(content: str) -> str:
    """Post a public note to Nostr"""

# memory_search
def memory_search(query: str, limit: int = 5) -> str:
    """Search your memories for relevant context"""

# memory_store
def memory_store(content: str, importance: str = "medium") -> str:
    """Store important information in long-term memory"""
    # importance: "low", "medium", or "high"

# add_allowed_npub / remove_allowed_npub
def add_allowed_npub(npub: str) -> str:
    """Add npub to allowed list"""

def remove_allowed_npub(npub: str) -> str:
    """Remove npub from allowed list"""

def list_allowed_npubs() -> str:
    """List all allowed npubs"""
```

### Manual Wrapper Functions (Alternative)

If you need custom wrappers:

```python
from dumclaw.skills import execute_skill
import asyncio

def set_admin_npub(npub: str) -> str:
    """Set admin npub for DM routing"""
    result = asyncio.run(execute_skill("set_admin_npub", npub=npub))
    return result.message

def send_dm(recipient: str, message: str) -> str:
    """Send encrypted DM to Nostr user"""
    result = asyncio.run(execute_skill("send_dm", recipient=recipient, message=message))
    return result.message

# Pass to Ollama
tools = [set_admin_npub, send_dm]
response = chat(model='qwen3', messages=messages, tools=tools)
```

---

## API Endpoints (Ollama Server)

```
GET  /api/tags      - List models
POST /api/chat      - Chat completion (with tools!)
POST /api/embed     - Generate embeddings
POST /api/generate  - Text generation
POST /api/ps        - List running models
```

### Chat with Tools (JSON)

```json
POST /api/chat
{
  "model": "qwen3",
  "messages": [{"role": "user", "content": "Use add with 5 and 3"}],
  "tools": [
    {
      "type": "function",
      "function": {
        "name": "add",
        "description": "Add two numbers",
        "parameters": {
          "type": "object",
          "required": ["a", "b"],
          "properties": {
            "a": {"type": "integer"},
            "b": {"type": "integer"}
          }
        }
      }
    }
  ]
}
```

### Tool Call Response

```json
{
  "message": {
    "role": "assistant",
    "content": "",
    "tool_calls": [
      {
        "function": {
          "name": "add",
          "arguments": {"a": 5, "b": 3}
        }
      }
    ]
  }
}
```

---

## Model Switching

```python
# Switch model (must support tool calling!)
config.set("llm.model", "qwen3")
config.save()

# Use new model
client.chat(model="qwen3", messages=[...], tools=[...])
```

---

## Embeddings

```python
client = OllamaClient()

# Single text
embeddings = client.embed(
    model='nomic-embed-text',
    input='Hello world'
)

# Batch
embeddings = client.embed(
    model='nomic-embed-text',
    input=['Hello', 'World']
)
```

---

## Error Handling

```python
from ollama import ResponseError

try:
    client.chat(model='unknown-model', messages=[...])
except ResponseError as e:
    print(f'Error: {e.error}')
    print(f'Status: {e.status_code}')
```

---

## Configuration

```toml
[llm]
provider = "ollama"
model = "qwen3"                    # Must support tool calling!
embedding_model = "nomic-embed-text"
ollama_url = "http://localhost:11434"
```

---

## Dependencies

```toml
ollama>=0.6.0
```

---

## Best Practices & Gotchas

### Type Casting
Tool call arguments from the model may not match exact types. Always cast in your functions:

```python
def add(a: int, b: int) -> int:
    return int(a) + int(b)  # Cast to prevent string concatenation "5" + "3" = "53"
```

### Message Loop Pattern
Include `tool_name` in tool result messages:

```python
while True:
    response = chat(model='qwen3', messages=messages, tools=tools)
    messages.append(response.message)
    
    if response.message.tool_calls:
        for tc in response.message.tool_calls:
            result = my_func(**tc.function.arguments)
            messages.append({
                "role": "tool",
                "tool_name": tc.function.name,  # Required!
                "content": str(result)
            })
    else:
        break
```

### Functions vs Dicts

| Approach | How | Recommendation |
|----------|-----|----------------|
| Functions | `tools=[my_func]` | ✅ Preferred - auto-generates schema |
| Dicts | `tools=[{"type": "function", "function": {...}}]` | Works - manual control |

### Admin-Only Skills
Some skills have `_admin_only = True`. Currently, filtering is handled at execution time - the skill checks if the caller is admin before proceeding.

---

## TODO

- [x] Basic OllamaClient with list_models, chat, embed
- [x] Tool calling (pass functions directly)
- [x] Connection health check (`is_healthy()` method)
- [ ] Async client support (AsyncClient)
- [ ] Streaming responses with tool calling
