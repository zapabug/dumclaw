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

Skills need wrapper functions for Ollama tool calling:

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

## TODO

- [x] Basic OllamaClient with list_models, chat, embed
- [x] Tool calling (pass functions directly)
- [ ] Async client support (AsyncClient)
- [ ] Streaming responses with tool calling
- [ ] Connection health check
