import json
from config import PRIVATE_KEY, PUBLIC_KEY

def run_skill(skill_execute, **kwargs):
    """
    Execute a skill with compatibility wrapper supporting direct input or hint-based execution.
    
    Parameters:
    - skill_execute: function - the skill's execute function
    - message: str - direct input to pass to the skill
    - message_hint: str - hint to generate persona response before execution
    
    Returns:
    - str - skill response
    """
    message = kwargs.get("message")
    message_hint = kwargs.get("message_hint")

    if message:
        return skill_execute(message=message)

    elif message_hint:
        # Generate persona response using Gerald's voice
        from llm import gerald_reply
        final = gerald_reply(message_hint)
        return skill_execute(message=final)

    else:
        return "No valid input provided."