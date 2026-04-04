"""
Persona System for Dumclaw

Personas are stored as .txt files in ~/.dumclaw/personas/
Each file contains a personality definition, max 4 sentences.
"""

from pathlib import Path

PERSONA_DIR = Path.home() / ".dumclaw" / "personas"
DEFAULT_PERSONA = "professional"


def get_persona(name: str | None = None) -> str:
    """
    Load persona by name. Falls back to 'default' if not found.

    Args:
        name: Persona name (e.g., 'default', 'grumpy', 'professional')
              If None, returns default persona.

    Returns:
        Persona definition string
    """
    if name is None:
        name = DEFAULT_PERSONA

    persona_file = PERSONA_DIR / f"{name}.txt"

    if persona_file.exists():
        return persona_file.read_text().strip()

    # Fallback to default
    default_file = PERSONA_DIR / f"{DEFAULT_PERSONA}.txt"
    if default_file.exists():
        return default_file.read_text().strip()

    # Ultimate fallback
    return "You are Gerald, a helpful assistant. Keep responses brief and helpful."


def list_personas() -> list[str]:
    """List available persona names."""
    if not PERSONA_DIR.exists():
        return [DEFAULT_PERSONA]

    return [p.stem for p in PERSONA_DIR.glob("*.txt")]
