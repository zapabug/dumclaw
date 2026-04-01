"""
Gerald's brain - 2-prompt approach for DUM tier (small LLM).

Pattern (NEVER 1 prompt on DUM tier):
1. Intent prompt: extract intent + entities (action, recipient, message_hint)
2. Execute skill based on intent
3. Reply prompt: format result in Gerald's voice using message_hint
"""

import json
from typing import Any

from src.dumclaw.llm import OllamaClient

OLLAMA_URL = "http://localhost:11434"
MODEL = "granite4:1b"

llm = OllamaClient(ollama_url=OLLAMA_URL)

# ---------------------------------------------------------------------------
# Gerald persona prompt (Reply)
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
# Intent prompt - extract action + entities (NEVER skip on DUM tier)
# ---------------------------------------------------------------------------

INTENT_PROMPT = """You are Gerald's brain. Read the user message and decide what action to take.

Available actions:
- reply    — just default conversation
- note     — post a public note
- weather  — fetch the weather
- dm       — send a DM to someone (extract name and message)

Extract also:
- recipient (for dm)
- message_hint (what the user wants to say)

Reply with ONLY a JSON object:
{"action": "...", "recipient": "...", "message_hint": "..."}

Examples:
User: "hey gerald how are you" → {"action": "reply", "recipient": null, "message_hint": null}
User: "whats the weather" → {"action": "weather", "recipient": null, "message_hint": null}
User: "post a note about bitcoin" → {"action": "note", "recipient": null, "message_hint": "about bitcoin"}
User: "send a dm to alex saying hello" → {"action": "dm", "recipient": "alex", "message_hint": "hello"}

Now decide:
"""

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


# ---------------------------------------------------------------------------
# LLM calls - 2-prompt approach for DUM tier
# ---------------------------------------------------------------------------

def extract_intent(user_prompt: str) -> dict:
    """
    Prompt 1: Extract intent + entities from user message.
    Returns: {"action": "...", "recipient": "...", "message_hint": "..."}
    """
    messages = [
        {"role": "system", "content": INTENT_PROMPT},
        {"role": "user", "content": user_prompt}
    ]
    
    response = llm.chat(model=MODEL, messages=messages)
    raw = response.message.content or ""
    
    # Try to parse JSON
    try:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        result = json.loads(cleaned)
        return {
            "action": result.get("action", "reply"),
            "recipient": result.get("recipient"),
            "message_hint": result.get("message_hint")
        }
    except (json.JSONDecodeError, AttributeError):
        pass
    
    # Fallback: keyword detection
    lower = raw.lower()
    if "dm" in lower:
        return {"action": "dm", "recipient": None, "message_hint": user_prompt}
    if "note" in lower:
        return {"action": "note", "recipient": None, "message_hint": user_prompt}
    if "weather" in lower:
        return {"action": "weather", "recipient": None, "message_hint": None}
    
    return {"action": "reply", "recipient": None, "message_hint": user_prompt}


def execute_skill(intent: dict) -> tuple[str, str]:
    """
    Execute skill based on intent.
    Returns: (skill_result, original_message_hint)
    """
    action = intent.get("action", "reply")
    recipient = intent.get("recipient")
    message_hint = intent.get("message_hint", "")
    
    if action == "weather":
        result = get_weather()
        return result, message_hint or "weather"
    
    if action == "note":
        content = message_hint or "Something happened"
        result = post_note(content)
        return result, message_hint
    
    if action == "dm" and recipient:
        message = message_hint or "Hello"
        result = send_dm_to(recipient, message)
        return result, message_hint
    
    # Default reply - just pass through
    return message_hint or "I got your message", message_hint


def format_gerald_reply(skill_result: str, message_hint: str | None = None, max_tokens: int = 80) -> str:
    """
    Prompt 2: Format result in Gerald's voice.
    Uses message_hint to personalize the reply.
    """
    context = f"Task result: {skill_result}"
    if message_hint:
        context += f"\nUser's original request: {message_hint}"
    
    messages = [
        {"role": "system", "content": GERALD_PROMPT},
        {"role": "user", "content": f"Based on this work:\n{context}\n\nGerald (complain first, then deliver):"}
    ]
    
    response = llm.chat(model=MODEL, messages=messages)
    return response.message.content or skill_result


def gerald_reply(prompt: str, max_tokens: int = 200, file_data: dict | None = None) -> str:
    """
    2-prompt approach for DUM tier (NEVER 1 prompt):
    1. Extract intent + entities
    2. Execute skill
    3. Format as Gerald response

    If file_data is provided, include file info in intent extraction.
    """
    # Check for Blossom hash reference
    if file_data is None and "sha256:" in prompt.lower():
        file_data = {"type": "blossom_ref", "hint": "user wants to analyze a file from Blossom"}

    # Step 1: Intent (include file context if present)
    context = prompt
    if file_data:
        if file_data.get("type") == "blossom_ref":
            context = f"[USER WANTS TO ANALYZE FILE FROM BLOSSOM]\n{prompt}"
        else:
            ftype = file_data.get("mime_type", "unknown")
            fsize = file_data.get("size", 0)
            context = f"[USER SENT A FILE: {ftype}, {fsize} bytes]\n{prompt}"
    
    intent = extract_intent(context)
    print(f"INTENT: {intent}")
    
    # Step 2: Execute skill
    skill_result, message_hint = execute_skill(intent)
    
    # Step 3: Reply in Gerald's voice
    return format_gerald_reply(skill_result, message_hint, max_tokens=max_tokens)


# ---------------------------------------------------------------------------
# Legacy compatibility
# ---------------------------------------------------------------------------

def call_ollama(prompt: str, max_tokens: int = 60) -> str:
    """Legacy wrapper for simple prompts."""
    messages = [{"role": "user", "content": prompt}]
    response = llm.chat(model=MODEL, messages=messages)
    return response.message.content or ""


def ask_llm(user_prompt: str, file_data: dict | None = None) -> tuple[str, str, dict]:
    """
    Legacy compatibility - returns (action, reply_text, extra).
    Simplified: just does the 2-prompt approach and returns reply.
    """
    reply = gerald_reply(user_prompt, file_data=file_data)
    return ("reply", reply, {})


def decide_action(user_prompt: str) -> dict:
    """Legacy compatibility."""
    return {"action": "reply"}


def decide_tool(user_prompt: str) -> str:
    """Legacy compatibility."""
    return "none"
