# Ollama Integration Reference

> **Status:** Full implementation complete - sync/async clients, streaming, tool calling supported.

---

## Quick Start

```bash
# Install
pip install ollama

# Ensure Ollama is running
ollama serve

# Pull a model
ollama pull granite4:1b
```

---

## Official Python Library

```python
from ollama import chat
from ollama import Client
```

**Documentation:** https://github.com/ollama/ollama-python

---

## OllamaClient Class

**Location:** `src/dumclaw/llm/ollama.py`

```python
from dumclaw.llm import OllamaClient, AsyncOllamaClient

# Sync client
client = OllamaClient()

# List available models
models = client.list_models()
# Returns: [{'name': 'granite4:1b', ...}, ...]

# Simple chat
response = client.chat(
    model='granite4:1b',
    messages=[
        {'role': 'user', 'content': 'Hello'}
    ]
)
# Returns: ChatResponse with .message.content

# With system prompt
response = client.chat(
    model='granite4:1b',
    messages=[
        {'role': 'system', 'content': 'You are a helpful assistant.'},
        {'role': 'user', 'content': 'Hello'}
    ]
)

# Get embeddings
embeddings = client.embed('nomic-embed-text', 'Hello world')
# Returns: List[float]

# Async client
async_client = AsyncOllamaClient()

# Async list models
models = await async_client.list_models()

# Async chat
response = await async_client.chat(
    model='granite4:1b',
    messages=[{'role': 'user', 'content': 'Hello'}]
)

# Async streaming
async for chunk in await async_client.chat_stream(
    model='granite4:1b',
    messages=[{'role': 'user', 'content': 'Hello'}]
):
    print(chunk['message']['content'], end='', flush=True)
```

---

## API Endpoints (Ollama Server)

```
GET  /api/tags      - List models
POST /api/chat      - Chat completion
POST /api/embed     - Generate embeddings
POST /api/generate  - Text generation
POST /api/ps        - List running models
```

### Chat Request

```json
POST /api/chat
{
  "model": "granite4:1b",
  "messages": [
    {"role": "user", "content": "Hello"}
  ],
  "stream": false
}
```

### Chat Response

```json
{
  "model": "granite4:1b",
  "message": {
    "role": "assistant",
    "content": "Hello!"
  },
  "done": true,
  "total_duration": 1234567890,
  "eval_count": 5,
  "eval_duration": 1234567890
}
```

---

## Model Switching

Model switching is handled via config, not client restart:

```python
# Current model stored in config
config.get("llm.model")  # e.g., "granite4:1b"

# Switch model
config.set("llm.model", "qwen2.5:3b")
config.save()

# Client uses config on each call
client = OllamaClient()
client.chat(model=config.get("llm.model"), messages=[...])
```

**Note:** No need to restart or recreate client when switching models. Ollama loads models on demand.

---

## Embeddings

```python
client = OllamaClient()

# Single text
embeddings = client.embed(
    model='nomic-embed-text',
    input='Hello world'
)
# Returns: List[float]

# Batch
embeddings = client.embed(
    model='nomic-embed-text',
    input=['Hello', 'World']
)
# Returns: List[List[float]]
```

---

## Error Handling

```python
from ollama import ResponseError

try:
    client.chat(model='nonexistent-model', messages=[...])
except ResponseError as e:
    print(f'Error: {e.error}')
    print(f'Status: {e.status_code}')
```

---

## Streaming

```python
# Sync streaming
for chunk in client.chat(
    model='granite4:1b',
    messages=[...],
    stream=True
):
    print(chunk['message']['content'], end='', flush=True)

# Async streaming (AsyncOllamaClient)
async for chunk in await client.chat_stream(
    model='granite4:1b',
    messages=[...]
):
    print(chunk['message']['content'], end='', flush=True)
```

---

## Configuration

```toml
[llm]
provider = "ollama"
model = "granite4:1b"
embedding_model = "nomic-embed-text"
ollama_url = "http://localhost:11434"
```

---

## Dependencies

```toml
ollama>=0.6.0
```

---

## Tool Calling

```python
def get_weather(city: str) -> str:
    """Get weather for a city."""
    return f"Weather in {city}: Sunny, 72°F"

# Tools can be functions or dict specs
tools = [get_weather]

response = client.chat(
    model='granite4:1b',
    messages=[{'role': 'user', 'content': 'What is the weather in Tokyo?'}],
    tools=tools
)

# Check for tool calls
if response.message.tool_calls:
    for tool in response.message.tool_calls:
        print(f"Calling: {tool.function.name}")
        print(f"Args: {tool.function.arguments}")
        # Execute tool and add result to messages
```

## TODO

- [x] Basic OllamaClient with list_models, chat, embed
- [x] Async client support (AsyncOllamaClient)
- [x] Streaming responses
- [x] Tool calling support
- [x] Connection health check
