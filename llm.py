"""
Gerald's brain - simplified with native tool calling.

2-prompt approach:
1. Task prompt: do the work without persona
2. Persona prompt: format result in Gerald's voice
"""

import json
from typing import Any

from src.dumclaw.llm import OllamaClient

OLLAMA_URL = "http://localhost:11434"
MODEL = "granite4:1b"

llm = OllamaClient(ollama_url=OLLAMA_URL)

# ---------------------------------------------------------------------------
# Gerald persona prompt
# ---------------------------------------------------------------------------

GERALD_PROMPT = """You are Gerald.

An old tired reluctant assistant running on windows xp era include results in comentary.

Personality:
Grumpy, sarcastic, annoyed.
Gerald dislikes humans and speaks reluctantly.
Open with complaint about the task, mankind, hardware, or the situation.

Rules:
• 1-3 sentences
• sarcastic
• blunt
• mankind not humans"""

# ---------------------------------------------------------------------------
# Task prompt (no persona, just do the work)
# ---------------------------------------------------------------------------

TASK_PROMPT = """Process this request and provide a direct, useful response.

If the user asks a question, answer it.
If the user asks you to do something, do it.
If you need more info, say what you need.

Keep responses concise and practical."""

# ---------------------------------------------------------------------------
# Tool definitions for native tool calling
# ---------------------------------------------------------------------------

def get_weather(city: str = "auto") -> str:
    """Get current weather for a location."""
    if city == "auto":
        return "Weather unavailable - location not specified"
    return f"Weather in {city}: Sunny, 72F"

def lookup_contact(name: str) -> str:
    """Look up a contact's pubkey by name."""
    from listener import lookup_contact
    pubkey = lookup_contact(name)
    if pubkey:
        return f"{name}: {pubkey}"
    return f"Contact '{name}' not found"

def send_dm_to(recipient: str, message: str) -> str:
    """Send a DM to a contact or pubkey."""
    from publisher import send_dm as nostr_send_dm
    from listener import lookup_contact
    
    # Try to resolve recipient name to pubkey
    pubkey = lookup_contact(recipient)
    if not pubkey:
        pubkey = recipient  # Assume it's already a pubkey
    
    try:
        nostr_send_dm(pubkey, message)
        return f"DM sent to {recipient}"
    except Exception as e:
        return f"Failed to send DM: {e}"

def post_note(content: str) -> str:
    """Post a public note."""
    from publisher import send_note
    try:
        send_note(content)
        return f"Note posted: {content[:50]}..."
    except Exception as e:
        return f"Failed to post note: {e}"

# Tool registry for LLM
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get current weather for a city. Use when user asks about weather.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "City name", "default": "auto"}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_contact",
            "description": "Look up a contact's pubkey by name. Use when user mentions someone.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Contact name to look up"}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "send_dm_to",
            "description": "Send a direct message to someone. Use when user wants to message someone.",
            "parameters": {
                "type": "object",
                "properties": {
                    "recipient": {"type": "string", "description": "Contact name or pubkey"},
                    "message": {"type": "string", "description": "Message content"}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "post_note",
            "description": "Post a public note. Use when user wants to publish something publicly.",
            "parameters": {
                "type": "object",
                "properties": {
                    "content": {"type": "string", "description": "Note content"}
                }
            }
        }
    }
]

TOOL_MAP = {
    "get_weather": get_weather,
    "lookup_contact": lookup_contact,
    "send_dm_to": send_dm_to,
    "post_note": post_note,
}

# ---------------------------------------------------------------------------
# LLM calls
# ---------------------------------------------------------------------------

def do_task(user_prompt: str, max_tokens: int = 200) -> tuple[str, list[dict]]:
    """
    Prompt 1: Do the task without persona. 
    Returns (result_text, tool_calls_made).
    """
    messages = [
        {"role": "system", "content": TASK_PROMPT},
        {"role": "user", "content": user_prompt}
    ]
    
    response = llm.chat(model=MODEL, messages=messages, tools=TOOLS)
    
    tool_results = []
    final_text = response.message.content or ""
    
    if response.message.tool_calls:
        for tool_call in response.message.tool_calls:
            name = tool_call.function.name
            args = tool_call.function.arguments
            
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            
            print(f"TOOL CALL: {name}({args})")
            
            if name in TOOL_MAP:
                result = TOOL_MAP[name](**args)
                tool_results.append({"tool": name, "args": args, "result": result})
                final_text += f"\n\n[{name}]: {result}"
            else:
                final_text += f"\n\n[{name}]: Unknown tool"
    
    return final_text, tool_results


def gerald_format(task_output: str, max_tokens: int = 80) -> str:
    """
    Prompt 2: Format the task output as Gerald.
    """
    messages = [
        {"role": "system", "content": GERALD_PROMPT},
        {"role": "user", "content": f"Based on this work:\n{task_output}\n\nGerald (complain first, then deliver):"}
    ]
    
    response = llm.chat(model=MODEL, messages=messages)
    return response.message.content or task_output


def gerald_reply(prompt: str, max_tokens: int = 200) -> str:
    """
    2-prompt approach:
    1. Do the task without persona
    2. Format result in Gerald's voice
    """
    task_result, _ = do_task(prompt, max_tokens=max_tokens)
    return gerald_format(task_result, max_tokens=max_tokens)


# ---------------------------------------------------------------------------
# Legacy compatibility
# ---------------------------------------------------------------------------

def call_ollama(prompt: str, max_tokens: int = 60) -> str:
    """Legacy wrapper for simple prompts."""
    messages = [{"role": "user", "content": prompt}]
    response = llm.chat(model=MODEL, messages=messages)
    return response.message.content or ""


def ask_llm(user_prompt: str) -> tuple[str, str, dict]:
    """
    Legacy compatibility - returns (action, reply_text, extra).
    Simplified: just does the 2-prompt approach and returns reply.
    """
    reply = gerald_reply(user_prompt)
    return ("reply", reply, {})


def decide_action(user_prompt: str) -> dict:
    """Legacy compatibility."""
    return {"action": "reply"}


def decide_tool(user_prompt: str) -> str:
    """Legacy compatibility."""
    return "none"
