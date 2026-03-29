# DumClaw Tool Implementation

> **Status:** Updated for modern native tool calling (2026-03-29)

## Summary

LLMs have evolved. Modern models (granite4, qwen2.5, llama3.1) have native tool calling.
No more JSON action routing - use Ollama's native function calling instead.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     GERALD'S BRAIN                          │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  User DM ──▶ llm.do_task() ──▶ [tool calls] ──▶ Results  │
│                          │                                  │
│                          ▼                                  │
│              llm.gerald_format() ──▶ Gerald persona        │
│                                                             │
│  Tools: get_weather, lookup_contact, send_dm_to, post_note │
└─────────────────────────────────────────────────────────────┘
```

## 2-Prompt Approach

1. **Task prompt**: Do the work without persona (get weather, look up contact, etc.)
2. **Persona prompt**: Format result in Gerald's voice

This gives Gerald more freedom - the task LLM does the work, Gerald just complains.

## Current Tools

| Tool | Parameters | Description |
|------|------------|-------------|
| `get_weather` | `city?: string` | Get weather for a location |
| `lookup_contact` | `name: string` | Look up a contact's pubkey |
| `send_dm_to` | `recipient: string, message: string` | Send a DM |
| `post_note` | `content: string` | Post a public note |

## Implementation (llm.py)

```python
from src.dumclaw.llm import OllamaClient

llm = OllamaClient()

# Tool definitions
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get current weather for a city.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "default": "auto"}
                }
            }
        }
    },
    # ... more tools
]

TOOL_MAP = {
    "get_weather": get_weather,
    "lookup_contact": lookup_contact,
    "send_dm_to": send_dm_to,
    "post_note": post_note,
}

def do_task(user_prompt):
    """Prompt 1: Do the work."""
    messages = [
        {"role": "system", "content": TASK_PROMPT},
        {"role": "user", "content": user_prompt}
    ]
    response = llm.chat(model="granite4:1b", messages=messages, tools=TOOLS)
    
    if response.message.tool_calls:
        for tool_call in response.message.tool_calls:
            result = TOOL_MAP[tool_call.function.name](**tool_call.function.arguments)
    return result

def gerald_format(task_output):
    """Prompt 2: Format as Gerald."""
    messages = [
        {"role": "system", "content": GERALD_PROMPT},
        {"role": "user", "content": f"Work done: {task_output}\n\nGerald:"}
    ]
    response = llm.chat(model="granite4:1b", messages=messages)
    return response.message.content

def gerald_reply(prompt):
    """Full 2-prompt flow."""
    task_result = do_task(prompt)
    return gerald_format(task_result)
```

## Privacy Shield

The local LLM acts as a **behavioral proxy**:

```
User → Local LLM → Tools → External Services
              ↑
         Only minimal info leaves
```

- External services see only the tool parameters (e.g., `city=Lisbon`)
- They don't see conversation history, user identity, or behavioral patterns
- Gerald decides what info is necessary

## File Structure

```
dumclaw/
├── llm.py              # Gerald's brain (tool calling + 2-prompt)
├── listener.py         # Receives DMs, queues commands
├── publisher.py        # Sends DMs, posts notes
├── config.py          # Keys
└── contacts.json      # Contact lookups
```

## Safeguards

| Tier | Tools | Behavior |
|------|-------|----------|
| READ-ONLY | `get_weather`, `lookup_contact` | Execute immediately |
| WRITE-REMOTE | `send_dm_to`, `post_note` | Execute + log |

### Future Safeguards (TODO)
- Rate limiting per sender
- Output sanitization (max length, nsec detection)
- Per-sender permission tiers

## Running

```bash
# Start listener
cd /home/tugajoe/develop/dumclaw
source venv/bin/activate
python3 listener.py

# Or use start script
./start_dumclaw.sh
```
