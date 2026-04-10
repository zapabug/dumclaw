"""
Dumclaw Admin Skill

Set the admin npub for DM routing.
"""

from typing import Any, cast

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

    async def execute(self, **kwargs: Any) -> SkillResult:
        """Set admin npub with bunker permission if needed."""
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
        signing_mode = config.get("signing.mode", "bot_keys")
        amber_approved = False

        if signing_mode == "nip46":
            bunker_pubkey = config.get("signing.bunker_pubkey")
            bunker_secret = config.get("signing.bunker_secret")
            relays = config.get("signing.relays")

            if bunker_pubkey:
                from ..network.nip46_client import connect_to_bunker

                print("[SetAdmin] Connecting to bunker for Amber approval...")
                bunker = await connect_to_bunker(bunker_pubkey, bunker_secret, relays)

                if not bunker:
                    return SkillResult(
                        success=False,
                        message="Could not connect to bunker. Check connection and try again.",
                        error="bunker_unreachable",
                    )

                print("[SetAdmin] Requesting Amber signature for admin npub...")
                import json
                import time

                event_data = {
                    "kind": 0,
                    "content": json.dumps({"admin": npub}),
                    "tags": [["admin", npub]],
                    "created_at": int(time.time()),
                }

                signed_event = await bunker.sign_event(json.dumps(event_data))
                await cast(Any, bunker).disconnect()

                if not signed_event:
                    return SkillResult(
                        success=False,
                        message="Permission denied. Could not sign event. Please try again or check bunker connection.",
                        error="permission_denied",
                    )

                signed = json.loads(signed_event)
                tags = signed.get("tags", [])
                for tag in tags:
                    if tag[0] == "admin" and len(tag) > 1:
                        npub = tag[1]
                        amber_approved = True
                        break

                print(f"[SetAdmin] Amber approved! Setting admin: {npub[:20]}...")
            else:
                return SkillResult(
                    success=False,
                    message="NIP-46 mode but no bunker configured.",
                    error="no_bunker",
                )
        else:
            amber_approved = True

        if amber_approved:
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
