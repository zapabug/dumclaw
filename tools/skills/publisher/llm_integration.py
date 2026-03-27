import json
from tools.skills.runtime.registry import discover_skills, load_skill_entrypoint

from tools.skills.runtime.controller import execute_skill
from tools.skills.runtime.executor import run_skill

from tools.skills.runtime.registry import discover_skills, load_skill_entrypoint

from publisher import (
    start_publisher,
    send_note,
    send_note_tagged,
    send_dm,
    publish_event
)

from config import PRIVATE_KEY, PUBLIC_KEY


def llm_routing_prompt(user_prompt):
    """LLM routing prompt for publisher actions."""
    return f"""You are Gerald's brain. Read the user message and decide what publisher action to take.

Available publisher actions:
   reply    — just default for conversation)
   note     — public post
   dm       — send a DM to a named contact (extract the name and message)

Reply with ONLY a JSON object. No other text.

Examples:
   User: "hey gerald how are you"
   {"action": "reply"}

   User: "post a note about how tired you are"
   {"action": "note"}

   User: "send a dm to alex saying hello"
   {"action": "dm", "contact": "alex", "message": "hello"}

Now decide:
"""


def gerald_persona_prompt():
    """Gerald persona prompt for publisher responses."""
    return """You are Gerald.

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


def call_llm(prompt, max_tokens=60):
    """Call the LLM with retry logic."""
    for attempt in range(3):  # Retry up to 3 times
        try:
            # This would be replaced with actual LLM call
            # For now, return a placeholder
            return json.dumps({"action": "reply"})
        except Exception as e:
            if attempt == 2:  # Last attempt
                raise
            print(f"LLM call failed (attempt {attempt+1}/3): {e}, retrying...")
            time.sleep(2 ** attempt)  # Exponential backoff


def decide_action(user_prompt):
    """Ask the LLM to pick an action."""
    raw = call_llm(llm_routing_prompt(user_prompt) + f"\nUser: \"{user_prompt}\"\n", max_tokens=80)
    
    # Try to parse JSON from the response
    try:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        decision = json.loads(cleaned)
        if isinstance(decision, dict) and "action" in decision:
            return decision
    except (json.JSONDecodeError, KeyError):
        pass

    # Fallback: look for known keywords
    lower = raw.lower()
    if "weather" in lower:
        return {"action": "weather"}
    if "note" in lower:
        return {"action": "note"}
    if "dm" in lower:
        return {"action": "dm"}

    # Default to reply
    return {"action": "reply"}


def gerald_reply(prompt, max_tokens=60):
    """Generate a Gerald-persona response."""
    final_prompt = f"""
{gerald_persona_prompt()}

{prompt}

Gerald:
"""
    return call_llm(final_prompt, max_tokens=max_tokens)


def process_user_message(user_prompt):
    """Process a user message and return (action, reply_text, extra)."""
    decision = decide_action(user_prompt)
    action = decision.get("action", "reply")

    if action == "note":
        note_content = decision.get("topic", user_prompt)
        send_note(note_content)
        reply_text = gerald_reply(f"Note posted: {note_content[:50]}{'...' if len(note_content) > 50 else ''}")
        return ("note", reply_text, {})

    if action == "dm":
        contact = decision.get("contact", "unknown").strip().lower()
        msg_hint = decision.get("message", user_prompt)
        
        # For now, just send a note as DM
        send_note(f"DM to {contact}: {msg_hint}")
        reply_text = gerald_reply(f"DM to {contact}: {msg_hint[:50]}{'...' if len(msg_hint) > 50 else ''}")
        return ("dm_contact", reply_text, {"contact": contact, "message_hint": msg_hint})

    # Default: just reply via DM
    reply_text = gerald_reply(f"User: {user_prompt}")
    return ("reply", reply_text, {})