"""
Dumclaw Skills Base Module

Base classes and interfaces for Dumclaw skills.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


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
    async def execute(self, **kwargs) -> SkillResult:
        """
        Execute the skill.

        Args:
            **kwargs: Skill-specific parameters

        Returns:
            SkillResult with success status and message
        """
        pass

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
