"""
Demo Hello Skill
A simple skill demonstrating the skill structure.

Usage:
    dumclaw skills run demo-hello --action greet --name Alice
    dumclaw skills run demo-hello --action echo --message "Hello!"
"""


def greet(name: str = "friend") -> dict:
    """
    Return a greeting message.
    
    Args:
        name: Name to greet
    
    Returns:
        Greeting response
    """
    greetings = [
        f"Hello, {name}!",
        f"Hey there, {name}!",
        f"What's up, {name}?",
    ]
    
    import random
    greeting = random.choice(greetings)
    
    return {
        "greeting": greeting,
        "name": name
    }


def echo(message: str) -> dict:
    """
    Echo back the input message.
    
    Args:
        message: Message to echo
    
    Returns:
        Echoed message
    """
    return {
        "echo": message,
        "length": len(message)
    }


def execute(**kwargs):
    """
    Default action dispatcher.
    Called when skill is run without specifying action.
    """
    action = kwargs.pop("action", "greet")
    
    if action == "greet":
        return greet(**kwargs)
    elif action == "echo":
        return echo(**kwargs)
    else:
        return {"error": f"Unknown action: {action}"}


if __name__ == "__main__":
    import json
    import sys
    
    args = {}
    for arg in sys.argv[1:]:
        if "=" in arg:
            key, value = arg.split("=", 1)
            args[key.lstrip("--")] = value
    
    result = execute(**args)
    print(json.dumps(result, indent=2))
