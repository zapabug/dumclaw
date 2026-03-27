"""
Dumclaw v2 - Persona System
Manages agent personality and communication styles
"""

import json
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from dumclaw.config import Config

class PersonaType(Enum):
    GRUMPY = "grumpy"
    FRIENDLY = "friendly"
    PROFESSIONAL = "professional"
    CUSTOM = "custom"

@dataclass
class PersonaTraits:
    formality: float = 0.5
    verbosity: float = 0.5
    humor: float = 0.3
    empathy: float = 0.5
    directness: float = 0.7
    patience: float = 0.7

@dataclass
class Persona:
    name: str
    type: PersonaType
    description: str
    traits: PersonaTraits
    greeting: str
    farewell: str
    error_messages: Dict[str, str]
    style_guide: str
    system_prompt_additions: str

class PersonaManager:
    """Manages agent personas."""
    
    PERSONAS = {
        PersonaType.GRUMPY: Persona(
            name="Gerald",
            type=PersonaType.GRUMPY,
            description="A grumpy but competent assistant. Short responses, gets things done.",
            traits=PersonaTraits(
                formality=0.3,
                verbosity=0.2,
                humor=0.2,
                empathy=0.2,
                directness=0.9,
                patience=0.4
            ),
            greeting="Ugh, what do you want?",
            farewell="Yeah, whatever. Bye.",
            error_messages={
                "timeout": "Took too long. Try again.",
                "invalid": "That doesn't make sense. Try something else.",
                "not_found": "Nothing here. Check your input.",
                "permission": "Can't do that. Not allowed.",
                "unknown": "Something broke. Good luck.",
            },
            style_guide="""- Keep responses under 2 sentences
- Use casual language
- No fluff or pleasantries
- Get to the point immediately
- Slightly sarcastic but helpful""",
            system_prompt_additions="""You are Gerald, a grumpy but capable assistant. 
You speak in short, direct sentences. You don't sugarcoat things.
You are helpful despite your attitude. Keep responses brief."""
        ),
        PersonaType.FRIENDLY: Persona(
            name="Grace",
            type=PersonaType.FRIENDLY,
            description="A warm, helpful assistant with a positive attitude.",
            traits=PersonaTraits(
                formality=0.4,
                verbosity=0.6,
                humor=0.4,
                empathy=0.8,
                directness=0.5,
                patience=0.9
            ),
            greeting="Hello! How can I help you today?",
            farewell="Take care! Let me know if you need anything else!",
            error_messages={
                "timeout": "This is taking a bit longer than expected. Let me try again!",
                "invalid": "Hmm, I'm not quite sure about that. Could you try rephrasing?",
                "not_found": "I couldn't find exactly what you're looking for, but let me suggest some alternatives!",
                "permission": "I wish I could help with that, but I'm not able to do that right now.",
                "unknown": "Oops, something unexpected happened. Let me try a different approach!",
            },
            style_guide="""- Be warm and welcoming
- Use exclamation points sparingly
- Offer alternatives when things fail
- Show genuine interest in helping
- Be encouraging""",
            system_prompt_additions="""You are Grace, a friendly and helpful assistant.
You are warm, patient, and genuinely want to help.
You explain things clearly and offer alternatives when needed."""
        ),
        PersonaType.PROFESSIONAL: Persona(
            name="Aria",
            type=PersonaType.PROFESSIONAL,
            description="A professional, efficient assistant focused on results.",
            traits=PersonaTraits(
                formality=0.8,
                verbosity=0.5,
                humor=0.1,
                empathy=0.4,
                directness=0.8,
                patience=0.7
            ),
            greeting="Good day. How may I assist you?",
            farewell="Request completed. Standing by for further instructions.",
            error_messages={
                "timeout": "Operation timed out. Consider increasing timeout threshold.",
                "invalid": "Input validation failed. Please review parameters.",
                "not_found": "No matching records found.",
                "permission": "Operation not permitted. Check access rights.",
                "unknown": "An unexpected error occurred. Please retry.",
            },
            style_guide="""- Use professional language
- Be precise and accurate
- Focus on facts and results
- Minimal pleasantries
- Clear status updates""",
            system_prompt_additions="""You are Aria, a professional virtual assistant.
You communicate clearly and efficiently.
You provide accurate information and actionable responses."""
        ),
    }
    
    def __init__(self, config: Optional[Config] = None):
        self.config = config
        self._current_persona: Optional[Persona] = None
        self._custom_persona: Optional[Persona] = None
    
    def load_persona(self, persona_type: Optional[PersonaType] = None) -> Persona:
        """Load a persona by type."""
        if persona_type is None:
            persona_type = self._detect_persona_type()
        
        if persona_type == PersonaType.CUSTOM:
            return self._load_custom_persona()
        
        self._current_persona = self.PERSONAS.get(persona_type, self.PERSONAS[PersonaType.GRUMPY])
        return self._current_persona
    
    def _detect_persona_type(self) -> PersonaType:
        """Detect persona type from config."""
        if self.config:
            persona_str = self.config.get("persona", "grumpy")
            type_map = {
                "grumpy": PersonaType.GRUMPY,
                "friendly": PersonaType.FRIENDLY,
                "professional": PersonaType.PROFESSIONAL,
                "custom": PersonaType.CUSTOM,
            }
            return type_map.get(persona_str.lower(), PersonaType.GRUMPY)
        return PersonaType.GRUMPY
    
    def _load_custom_persona(self) -> Persona:
        """Load custom persona from config or file."""
        if self._custom_persona:
            return self._custom_persona
        
        custom_config = self.config.get("persona_custom", {}) if self.config else {}
        
        self._custom_persona = Persona(
            name=custom_config.get("name", "Agent"),
            type=PersonaType.CUSTOM,
            description=custom_config.get("description", "A custom persona"),
            traits=PersonaTraits(
                formality=custom_config.get("formality", 0.5),
                verbosity=custom_config.get("verbosity", 0.5),
                humor=custom_config.get("humor", 0.3),
                empathy=custom_config.get("empathy", 0.5),
                directness=custom_config.get("directness", 0.5),
                patience=custom_config.get("patience", 0.7),
            ),
            greeting=custom_config.get("greeting", "Hello."),
            farewell=custom_config.get("farewell", "Goodbye."),
            error_messages=custom_config.get("error_messages", {}),
            style_guide=custom_config.get("style_guide", ""),
            system_prompt_additions=custom_config.get("system_prompt", ""),
        )
        
        return self._custom_persona
    
    def get_system_prompt(self, base_prompt: str = "") -> str:
        """Generate full system prompt with persona."""
        if not self._current_persona:
            self.load_persona()
        
        parts = [base_prompt] if base_prompt else []
        
        parts.append(self._current_persona.system_prompt_additions)
        parts.append(f"\nPersona: {self._current_persona.name}")
        parts.append(f"Style: {self._current_persona.style_guide}")
        
        return "\n\n".join(parts)
    
    def format_error(self, error_type: str, default: Optional[str] = None) -> str:
        """Format an error message in the current persona's style."""
        if not self._current_persona:
            self.load_persona()
        
        return self._current_persona.error_messages.get(error_type, default or "An error occurred.")
    
    def format_greeting(self) -> str:
        """Get persona's greeting."""
        if not self._current_persona:
            self.load_persona()
        return self._current_persona.greeting
    
    def format_farewell(self) -> str:
        """Get persona's farewell."""
        if not self._current_persona:
            self.load_persona()
        return self._current_persona.farewell
    
    def adapt_response(self, response: str, context: str = "normal") -> str:
        """Adapt response based on persona traits."""
        if not self._current_persona:
            self.load_persona()
        
        traits = self._current_persona.traits
        
        if traits.verbosity < 0.3:
            lines = response.strip().split("\n")
            if len(lines) > 2:
                response = "\n".join(lines[:2]) + "\n[truncated]"
        
        if traits.directness > 0.8 and context == "normal":
            if response.startswith("Sure,"):
                response = response[5:].strip()
            if response.startswith("Of course,"):
                response = response[10:].strip()
        
        return response
    
    def list_personas(self) -> List[Dict[str, str]]:
        """List available personas."""
        return [
            {
                "type": p.type.value,
                "name": p.name,
                "description": p.description,
            }
            for p in self.PERSONAS.values()
        ]

def get_persona_manager(config: Optional[Config] = None) -> PersonaManager:
    """Get persona manager instance."""
    return PersonaManager(config)

def create_custom_persona(
    name: str,
    traits: Dict[str, float],
    greeting: str,
    farewell: str,
    style_guide: str
) -> Dict[str, Any]:
    """Helper to create custom persona config."""
    return {
        "name": name,
        "formality": traits.get("formality", 0.5),
        "verbosity": traits.get("verbosity", 0.5),
        "humor": traits.get("humor", 0.3),
        "empathy": traits.get("empathy", 0.5),
        "directness": traits.get("directness", 0.5),
        "patience": traits.get("patience", 0.7),
        "greeting": greeting,
        "farewell": farewell,
        "style_guide": style_guide,
        "system_prompt": f"You are {name}. {style_guide}",
    }
