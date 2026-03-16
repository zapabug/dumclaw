import json
import time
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


def gerald_reply(prompt, max_tokens=60):
    """Generate a Gerald-persona response."""
    final_prompt = f"""
{gerald_persona_prompt()}

{prompt}

Gerald:
"""
    # For now, return a placeholder response
    return f"Ugh, fine. {prompt[:50]}{'...' if len(prompt) > 50 else ''}"


def execute(message=""):
    """
    Publisher skill entrypoint.
    
    Parameters:
    - message: str - the content to process
    
    Returns a string response.
    """
    # If no content provided, return a placeholder
    if not message:
        return gerald_reply("Publisher skill ready (no content provided)")
    
    try:
        # Start the publisher system if not already running
        start_publisher()
        
        # Default to sending a note
        send_note(message)
        
        # Generate Gerald's response
        reply_text = gerald_reply(f"Note posted: {message[:50]}{'...' if len(message) > 50 else ''}")
        return reply_text
        
    except Exception as e:
        error_msg = f"Failed to process message: {str(e)}"
        return gerald_reply(error_msg)