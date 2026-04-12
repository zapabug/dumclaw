"""
Admin skills for Dumclaw.

Only admin_npub can use these skills.
"""

from typing import Any

from ..config import Config
from .base import BaseSkill, SkillResult


class AddAllowedNpubSkill(BaseSkill):
    """Skill for adding an allowed npub (admin only)."""

    _admin_only = True

    @property
    def name(self) -> str:
        return "add_allowed_npub"

    @property
    def description(self) -> str:
        return (
            "Add another npub to the allowed list. This allows them to message Dumclaw. "
            "Only the admin can use this command."
        )

    def get_parameters(self) -> dict[str, Any]:
        return {
            "npub": {
                "type": "string",
                "description": "The npub to allow (starts with npub1...)",
            },
        }

    def get_required_params(self) -> list[str]:
        return ["npub"]

    async def execute(self, npub: str = "") -> SkillResult:  # type: ignore[override]
        if not npub:
            return SkillResult(
                success=False,
                message="npub is required.",
                error="missing_npub",
            )

        if not npub.startswith("npub1"):
            return SkillResult(
                success=False,
                message="Invalid npub format. Must start with 'npub1'.",
                error="invalid_format",
            )

        try:
            from nostr_sdk import PublicKey

            PublicKey.parse(npub)
        except Exception:
            return SkillResult(
                success=False,
                message="Invalid npub.",
                error="invalid_npub",
            )

        config = Config.load()
        signing_mode = config.get("signing.mode", "bot_keys")
        amber_approved = False

        if signing_mode == "nip46":
            from ..network.nip46_client import create_bunker_client, get_bunker_client

            bunker = get_bunker_client()
            if not bunker:
                bunker = await create_bunker_client()

            if not bunker:
                return SkillResult(
                    success=False,
                    message="Could not connect to bunker.",
                    error="bunker_unreachable",
                )

            import json
            import time

            event_data = {
                "kind": 0,
                "content": json.dumps({"action": "add_allowed_npub", "npub": npub}),
                "tags": [["allowed", npub]],
                "created_at": int(time.time()),
            }

            signed_event = await bunker.sign_event(json.dumps(event_data))

            if not signed_event:
                return SkillResult(
                    success=False,
                    message="Permission denied. Could not sign event.",
                    error="permission_denied",
                )

            signed = json.loads(signed_event)
            tags = signed.get("tags", [])
            for tag in tags:
                if tag[0] == "allowed" and len(tag) > 1:
                    amber_approved = True
                    break
        else:
            amber_approved = True

        if not amber_approved:
            return SkillResult(
                success=False,
                message="Bunker permission denied.",
                error="permission_denied",
            )

        current_allowed = config.get("security.allowed_npubs", [])
        if not isinstance(current_allowed, list):
            current_allowed = []

        if npub in current_allowed:
            return SkillResult(
                success=True,
                message="npub is already in allowed list.",
            )

        admin_npub = config.get("security.admin_npub")
        if admin_npub and npub == admin_npub:
            return SkillResult(
                success=True,
                message="This npub is already the admin.",
            )

        current_allowed.append(npub)
        config.set("security.allowed_npubs", current_allowed)
        config.save()

        return SkillResult(
            success=True,
            message=f"Added {npub[:20]}... to allowed list.",
        )


class RemoveAllowedNpubSkill(BaseSkill):
    """Skill for removing an allowed npub (admin only)."""

    _admin_only = True

    @property
    def name(self) -> str:
        return "remove_allowed_npub"

    @property
    def description(self) -> str:
        return "Remove an npub from the allowed list. Only the admin can use this command."

    def get_parameters(self) -> dict[str, Any]:
        return {
            "npub": {
                "type": "string",
                "description": "The npub to remove from allowed list (starts with npub1...)",
            },
        }

    def get_required_params(self) -> list[str]:
        return ["npub"]

    async def execute(self, npub: str = "") -> SkillResult:  # type: ignore[override]
        if not npub:
            return SkillResult(
                success=False,
                message="npub is required.",
                error="missing_npub",
            )

        config = Config.load()
        signing_mode = config.get("signing.mode", "bot_keys")
        amber_approved = False

        if signing_mode == "nip46":
            from ..network.nip46_client import create_bunker_client, get_bunker_client

            bunker = get_bunker_client()
            if not bunker:
                bunker = await create_bunker_client()

            if not bunker:
                return SkillResult(
                    success=False,
                    message="Could not connect to bunker.",
                    error="bunker_unreachable",
                )

            import json
            import time

            event_data = {
                "kind": 0,
                "content": json.dumps({"action": "remove_allowed_npub", "npub": npub}),
                "tags": [["remove_allowed", npub]],
                "created_at": int(time.time()),
            }

            signed_event = await bunker.sign_event(json.dumps(event_data))

            if not signed_event:
                return SkillResult(
                    success=False,
                    message="Permission denied. Could not sign event.",
                    error="permission_denied",
                )

            signed = json.loads(signed_event)
            tags = signed.get("tags", [])
            for tag in tags:
                if tag[0] == "remove_allowed" and len(tag) > 1:
                    amber_approved = True
                    break
        else:
            amber_approved = True

        if not amber_approved:
            return SkillResult(
                success=False,
                message="Bunker permission denied.",
                error="permission_denied",
            )

        current_allowed = config.get("security.allowed_npubs", [])
        if not isinstance(current_allowed, list):
            current_allowed = []

        if npub not in current_allowed:
            return SkillResult(
                success=False,
                message="npub not in allowed list.",
                error="not_found",
            )

        current_allowed.remove(npub)
        config.set("security.allowed_npubs", current_allowed)
        config.save()

        return SkillResult(
            success=True,
            message=f"Removed {npub[:20]}... from allowed list.",
        )


class ListAllowedNpubsSkill(BaseSkill):
    """Skill for listing allowed npubs (admin only)."""

    _admin_only = True

    @property
    def name(self) -> str:
        return "list_allowed_npubs"

    @property
    def description(self) -> str:
        return "List all npubs in the allowed list. Only the admin can use this command."

    def get_parameters(self) -> dict[str, Any]:
        return {}

    async def execute(self) -> SkillResult:  # type: ignore[override]
        config = Config.load()
        admin_npub = config.get("security.admin_npub")

        if not admin_npub:
            return SkillResult(
                success=False,
                message="No admin set.",
                error="no_admin",
            )

        allowed_npubs = config.get("security.allowed_npubs", [])
        if not isinstance(allowed_npubs, list):
            allowed_npubs = []

        lines = [f"Admin: {admin_npub[:20]}..."]
        if allowed_npubs:
            lines.append("Allowed:")
            for npub in allowed_npubs:
                lines.append(f"  - {npub[:20]}...")
        else:
            lines.append("Allowed: (none)")

        return SkillResult(
            success=True,
            message="\n".join(lines),
            data={"admin": admin_npub, "allowed": allowed_npubs},
        )


_add_allowed_skill: AddAllowedNpubSkill | None = None
_remove_allowed_skill: RemoveAllowedNpubSkill | None = None
_list_allowed_skill: ListAllowedNpubsSkill | None = None


def get_add_allowed_npub_skill() -> AddAllowedNpubSkill:
    global _add_allowed_skill
    if _add_allowed_skill is None:
        _add_allowed_skill = AddAllowedNpubSkill()
    return _add_allowed_skill


def get_remove_allowed_npub_skill() -> RemoveAllowedNpubSkill:
    global _remove_allowed_skill
    if _remove_allowed_skill is None:
        _remove_allowed_skill = RemoveAllowedNpubSkill()
    return _remove_allowed_skill


def get_list_allowed_npub_skill() -> ListAllowedNpubsSkill:
    global _list_allowed_skill
    if _list_allowed_skill is None:
        _list_allowed_skill = ListAllowedNpubsSkill()
    return _list_allowed_skill
