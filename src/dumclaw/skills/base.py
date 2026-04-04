"""
Dumclaw Skills Base Module

Base classes and interfaces for Dumclaw skills.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, cast

from ..config import Config


@dataclass
class SkillScope:
    """Defines which modes can access a skill."""

    modes: set[str] = field(default_factory=lambda: {"dum", "agent", "pro"})
    user_enabled: bool = True
    requires_confirmation: bool = False
    category: str = "general"  # general, nostr, memory, admin
    cli_enabled: bool = True  # Whether skill is available in CLI mode


def is_admin(npub: str) -> bool:
    """Check if an npub is the admin."""
    config = Config.load()
    admin_npub = config.get("security.admin_npub")
    if not admin_npub or not npub:
        return False

    if npub.startswith("npub1") and cast(str, admin_npub).startswith("npub1"):
        return npub == cast(str, admin_npub)

    try:
        from nostr_sdk import PublicKey

        npub_hex = PublicKey.parse(npub).to_hex()
        admin_hex = PublicKey.parse(admin_npub).to_hex()
        return npub_hex.lower() == admin_hex.lower()
    except Exception:
        return False


def is_allowed(npub: str) -> bool:
    """Check if an npub is admin or in allowed list."""
    if is_admin(npub):
        return True

    config = Config.load()
    allowed_npubs = config.get("security.allowed_npubs", [])
    if not allowed_npubs:
        return False

    if not isinstance(allowed_npubs, list):
        allowed_npubs = [allowed_npubs]

    for allowed in allowed_npubs:
        if npub == allowed:
            return True
        try:
            from nostr_sdk import PublicKey

            npub_hex = PublicKey.parse(npub).to_hex()
            allowed_hex = PublicKey.parse(allowed).to_hex()
            if npub_hex.lower() == allowed_hex.lower():
                return True
        except Exception:
            pass

    return False


@dataclass
class SkillResult:
    """Result from executing a skill."""

    success: bool
    message: str
    data: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


@dataclass
class SkillDefinition:
    """Definition of a skill for LLM tool calling."""

    name: str
    description: str
    parameters: dict[str, Any]
    required: list[str] = field(default_factory=list)

    def to_openai_format(self) -> dict[str, Any]:
        """Convert to OpenAI tool format."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": self.parameters,
                    "required": self.required,
                },
            },
        }


class BaseSkill(ABC):
    """
    Base class for Dumclaw skills.

    Skills are LLM-accessible functions that can perform actions
    like sending DMs, searching memories, etc.
    """

    _admin_only: bool = False

    @property
    @abstractmethod
    def name(self) -> str:
        """Skill name (used in tool calls)."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Skill description for LLM."""
        pass

    @abstractmethod
    async def execute(self, **kwargs: Any) -> SkillResult:
        """
        Execute the skill.

        Args:
            **kwargs: Skill-specific parameters

        Returns:
            SkillResult with success status and message
        """
        pass

    @property
    def admin_only(self) -> bool:
        """Whether this skill can only be used by admin."""
        return self._admin_only

    @property
    def scope(self) -> SkillScope:
        """Get the skill scope for mode filtering."""
        return SkillScope()

    def get_definition(self) -> SkillDefinition:
        """Get the skill definition for LLM tool calling."""
        return SkillDefinition(
            name=self.name,
            description=self.description,
            parameters=self.get_parameters(),
            required=self.get_required_params(),
        )

    def get_parameters(self) -> dict[str, Any]:
        """Get parameter schema (override in subclasses)."""
        return {}

    def get_required_params(self) -> list[str]:
        """Get required parameter names (override in subclasses)."""
        return []

    def to_tool_definition(self) -> dict[str, Any]:
        """Get OpenAI-style tool definition."""
        return self.get_definition().to_openai_format()
