# Ollama Integration Reference

> **Status:** Basic implementation complete. Async and tool calling to be added later.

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
from dumclaw.llm import OllamaClient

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
# Returns: {'message': {'role': 'assistant', 'content': 'Hi!'}, ...}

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

## Streaming (Future)

```python
# Not implemented yet - to be added with async support

for chunk in client.chat(
    model='granite4:1b',
    messages=[...],
    stream=True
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

## TODO

- [x] Basic OllamaClient with list_models, chat, embed
- [ ] Async client support (AsyncClient)
- [ ] Streaming responses
- [ ] Tool calling support
- [ ] Connection health check
