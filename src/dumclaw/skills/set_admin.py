"""
Dumclaw Admin Skill

Set the admin npub for DM routing.
"""

from typing import Any

from ..config import Config
from .base import BaseSkill, SkillResult


class SetAdminSkill(BaseSkill):
    """Skill for setting the admin npub."""

    @property
    def name(self) -> str:
        return "set_admin_npub"

    @property
    def description(self) -> str:
        return (
            "Set your npub as the admin. This allows Dumclaw to fetch your follows "
            "and send DMs to your contacts. You only need to do this once."
        )

    def get_parameters(self) -> dict[str, Any]:
        return {
            "npub": {
                "type": "string",
                "description": "Your npub (starts with npub1...)",
            },
        }

    def get_required_params(self) -> list[str]:
        return ["npub"]

    async def execute(self, **kwargs) -> SkillResult:
        """Set admin npub."""
        npub = kwargs.get("npub")

        if not npub:
            return SkillResult(
                success=False,
                message="npub is required. Hint: Provide your npub starting with npub1...",
                error="missing_npub",
            )

        if not npub.startswith("npub1"):
            return SkillResult(
                success=False,
                message="Invalid npub format. Hint: npubs start with 'npub1'. Example: npub1abc123...",
                error="invalid_format",
            )

        try:
            from nostr_sdk import PublicKey

            PublicKey.parse(npub)
        except Exception:
            return SkillResult(
                success=False,
                message="Invalid npub. Hint: Check your npub and try again.",
                error="invalid_npub",
            )

        config = Config.load()
        config.set("security.admin_npub", npub)
        config.save()

        return SkillResult(
            success=True,
            message="Admin npub set. Done! Hint: Your follows will be synced for DM routing.",
            data={"admin_npub": npub},
        )


def get_set_admin_skill() -> SetAdminSkill:
    """Get set admin skill instance."""
    return SetAdminSkill()
