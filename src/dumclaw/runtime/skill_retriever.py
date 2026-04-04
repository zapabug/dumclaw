"""
Skill Retriever Module

Retrieves relevant skills for user message to minimize context injection.
Shows only 3-4 relevant skills instead of full skill scope.
"""

import math
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..config import Config


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Calculate cosine similarity between two vectors."""
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


class SkillRetriever:
    """Retrieve relevant skills for user message."""

    SKILL_DEFINITIONS = [
        {
            "name": "send_dm",
            "description": "send encrypted DM to Nostr contact",
            "keywords": ["dm", "send", "message", "to", "contact"],
        },
        {
            "name": "post_note",
            "description": "post public note to Nostr",
            "keywords": ["post", "note", "public", "publish", "tweet"],
        },
    ]

    LIST_INTENTS = [
        "list",
        "what can",
        "what do you",
        "available",
        "show me skills",
        "show skills",
        "skills",
    ]

    def __init__(self, config: "Config | None" = None):
        self.config = config

    def _load_config(self) -> "Config":
        if self.config is None:
            from ..config import Config

            self.config = Config.load()
        return self.config

    def get_skills(self, message: str) -> list[dict]:
        """Get relevant skills for message.

        Returns:
            List of skill dicts with 'name' and optional 'description'.
        """
        if self._is_list_request(message):
            return self.get_all_skills()

        config = self._load_config()
        if config.get("skills.semantic_retrieval", True):
            return self._semantic_retrieve(message)

        return self._keyword_retrieve(message)

    def get_skill_names(self, message: str) -> list[str]:
        """Get just skill names for minimal presentation."""
        skills = self.get_skills(message)
        return [s["name"] for s in skills]

    def get_all_skills(self) -> list[dict]:
        """Get all skills with descriptions (for explicit list requests)."""
        return [
            {
                "name": s["name"],
                "description": s["description"],
            }
            for s in self.SKILL_DEFINITIONS
        ]

    def _is_list_request(self, message: str) -> bool:
        """Check if user is explicitly asking for skill list."""
        message_lower = message.lower().strip()
        return any(intent in message_lower for intent in self.LIST_INTENTS)

    def _keyword_retrieve(self, message: str) -> list[dict]:
        """Keyword-based retrieval."""
        message_lower = message.lower()
        config = self._load_config()
        max_skills = config.get("skills.max_skills_shown", 3)

        scores = []
        for skill in self.SKILL_DEFINITIONS:
            score = sum(1 for kw in skill["keywords"] if kw in message_lower)
            scores.append((skill["name"], score))

        scores.sort(key=lambda x: x[1], reverse=True)
        top_skills = [name for name, _ in scores[:max_skills]]

        return [{"name": name} for name in top_skills]

    def get_system_hint(self, message: str) -> str:
        """Generate minimal system hint for model."""
        from .persona import get_persona

        skills = self.get_skills(message)

        if len(skills) > 1 and all("description" in s for s in skills):
            skill_list = ", ".join([f'"{s["name"]}": {s["description"]}' for s in skills])
        else:
            skill_list = ", ".join([f'"{s["name"]}"' for s in skills])

        config = self._load_config()
        persona_name = config.get("agent.persona", "default")
        base_prompt = get_persona(persona_name)

        signing_mode = config.get("signing.mode")
        admin_npub = config.get("security.admin_npub")

        if signing_mode == "nip46" and not admin_npub:
            setup_prompt = (
                " IMPORTANT: Please ask the user for their npub to set as admin. "
                "Example: 'Please provide your npub to complete setup.'"
            )
        else:
            setup_prompt = ""

        if not skill_list:
            return base_prompt + setup_prompt

        return f"""{base_prompt}{setup_prompt}

Available tools: {skill_list}

If user asks to send a DM or post a note, use the tool. Otherwise, just respond normally."""

    def _semantic_retrieve(self, message: str) -> list[dict]:
        """Semantic retrieval using embeddings."""
        try:
            from ..memory import embed

            message_emb = embed(message)
            config = self._load_config()

            scored = []
            for skill in self.SKILL_DEFINITIONS:
                skill_emb = embed(skill["description"])
                score = cosine_similarity(message_emb, skill_emb)
                scored.append((skill["name"], score))

            scored.sort(key=lambda x: x[1], reverse=True)
            max_skills = config.get("skills.max_skills_shown", 3)

            return [{"name": name} for name, _ in scored[:max_skills]]
        except Exception:
            return self._keyword_retrieve(message)
