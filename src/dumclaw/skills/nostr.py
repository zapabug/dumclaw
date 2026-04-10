"""
Nostr skills for Dumclaw.

Send DMs, replies, and post public notes.
"""

from pathlib import Path
from typing import Any, cast

from ..config import Config
from .base import BaseSkill, SkillResult, SkillScope

PENDING_DMS_FILE: Path | None = None


def _get_pending_file() -> Path:
    global PENDING_DMS_FILE
    if PENDING_DMS_FILE is None:
        PENDING_DMS_FILE = Path.home() / ".dumclaw" / "pending_dms.json"
    return PENDING_DMS_FILE


class ReplyToDMSkill(BaseSkill):
    """Skill for replying to a specific DM."""

    @property
    def name(self) -> str:
        return "reply_dm"

    @property
    def description(self) -> str:
        return (
            "Reply to a specific DM you received. Use this when you want to respond "
            "to a message someone sent you. You need the event ID of the DM you're replying to."
        )

    def get_parameters(self) -> dict[str, Any]:
        return {
            "message": {
                "type": "string",
                "description": "Your reply message",
            },
            "reply_to_event_id": {
                "type": "string",
                "description": "The event ID of the DM you're replying to",
            },
        }

    def get_required_params(self) -> list[str]:
        return ["message", "reply_to_event_id"]

    @property
    def scope(self) -> SkillScope:
        return SkillScope(
            modes={"agent", "pro"},
            category="nostr",
            cli_enabled=False,
        )

    async def execute(self, message: str, reply_to_event_id: str = "") -> SkillResult:  # type: ignore[override]
        if not message:
            return SkillResult(
                success=False,
                message="Message is required.",
                error="missing_message",
            )

        if not reply_to_event_id:
            return SkillResult(
                success=False,
                message="Reply event ID is required. Provide the event ID of the DM you're replying to.",
                error="missing_event_id",
            )

        config = Config.load()
        signing_mode = config.get("signing.mode", "bot_keys")

        if signing_mode == "nip46":
            return await self._send_via_nip46(reply_to_event_id, message)
        else:
            return await self._send_via_bot_keys(reply_to_event_id, message)

    async def _send_via_nip46(self, reply_to_event_id: str, message: str) -> SkillResult:
        from ..network.nip46_client import connect_to_bunker

        bunker_pubkey = Config.load().get("signing.bunker_pubkey")
        secret = Config.load().get("signing.bunker_secret")
        relays = Config.load().get("network.relays", [])

        if isinstance(relays, str):
            relays = [relays]

        if not bunker_pubkey:
            return SkillResult(
                success=False,
                message="No bunker configured.",
                error="no_bunker",
            )

        try:
            client = await connect_to_bunker(
                bunker_pubkey=bunker_pubkey,
                passphrase=secret,
                relays=relays,
            )

            if not client:
                return SkillResult(
                    success=False,
                    message="Could not connect to bunker.",
                    error="connection_failed",
                )

            success = await client.send_dm(recipient_npub="", message=message)
            await cast(Any, client).disconnect()

            if success:
                return SkillResult(
                    success=True,
                    message="Reply sent! Done!",
                    data={"confirmed": True},
                )

            return SkillResult(
                success=False,
                message="Failed to send reply.",
                error="send_failed",
            )

        except Exception as e:
            return SkillResult(
                success=False,
                message=f"Error sending reply: {str(e)}",
                error=str(e),
            )

    async def _send_via_bot_keys(self, reply_to_event_id: str, message: str) -> SkillResult:
        from nostr_sdk import Client, Event, Keys, Kind, PublicKey, nip04_encrypt

        nsec = Config.load().get("agent.nsec")
        relays = Config.load().get("network.relays", [])

        if isinstance(relays, str):
            relays = [relays]

        if not nsec:
            return SkillResult(
                success=False,
                message="No signing key configured.",
                error="no_keys",
            )

        try:
            keys = Keys.parse(nsec)

            recipient_pubkey_hex = await self._get_recipient_from_event(reply_to_event_id)
            if not recipient_pubkey_hex:
                return SkillResult(
                    success=False,
                    message="Could not find the original DM sender.",
                    error="sender_not_found",
                )

            recipient_pk = PublicKey.parse(recipient_pubkey_hex)
            encrypted = nip04_encrypt(keys.secret_key(), recipient_pk, message)

            tags = [
                ["p", recipient_pk.to_hex()],
                ["e", reply_to_event_id, "", "reply"],
            ]

            event = Event(
                pubkey=keys.public_key().to_hex(),
                kind=Kind(4),
                tags=tags,
                content=encrypted,
            )
            keys.sign_event(event)

            client = Client()
            for relay in relays:
                try:
                    await client.add_relay(relay)
                except Exception:
                    pass

            await client.connect()
            await client.send_event(event)
            await client.disconnect()

            return SkillResult(
                success=True,
                message="Reply sent! Done!",
                data={"confirmed": True},
            )

        except Exception as e:
            return SkillResult(
                success=False,
                message=f"Error sending reply: {str(e)}",
                error=str(e),
            )

    async def _get_recipient_from_event(self, event_id: str) -> str | None:
        return None


class PostNoteSkill(BaseSkill):
    """Skill for posting public notes (kind 1)."""

    @property
    def name(self) -> str:
        return "post_note"

    @property
    def description(self) -> str:
        return (
            "Post a public note to Nostr. Everyone can see this. "
            "Use this to share thoughts, updates, or reply publicly. "
            "For private messages, use send_dm instead."
        )

    def get_parameters(self) -> dict[str, Any]:
        return {
            "content": {
                "type": "string",
                "description": "The note content (max 1000 characters recommended)",
            },
            "reply_to": {
                "type": "string",
                "description": "Optional: Event ID to reply to (creates a thread)",
            },
        }

    def get_required_params(self) -> list[str]:
        return ["content"]

    @property
    def scope(self) -> SkillScope:
        return SkillScope(
            modes={"agent", "pro"},
            category="nostr",
            cli_enabled=False,
        )

    async def execute(self, content: str, reply_to: str = "") -> SkillResult:  # type: ignore[override]
        if not content:
            return SkillResult(
                success=False,
                message="Note content is required.",
                error="missing_content",
            )

        if len(content) > 1000:
            content = content[:997] + "..."

        config = Config.load()
        signing_mode = config.get("signing.mode", "bot_keys")

        if signing_mode == "nip46":
            return await self._send_via_nip46(content, reply_to)
        else:
            return await self._send_via_bot_keys(content, reply_to)

    async def _send_via_nip46(self, content: str, reply_to: str) -> SkillResult:
        from ..network.nip46_client import connect_to_bunker

        bunker_pubkey = Config.load().get("signing.bunker_pubkey")
        secret = Config.load().get("signing.bunker_secret")
        relays = Config.load().get("network.relays", [])

        if isinstance(relays, str):
            relays = [relays]

        if not bunker_pubkey:
            return SkillResult(
                success=False,
                message="No bunker configured.",
                error="no_bunker",
            )

        try:
            client = await connect_to_bunker(
                bunker_pubkey=bunker_pubkey,
                passphrase=secret,
                relays=relays,
            )

            if not client:
                return SkillResult(
                    success=False,
                    message="Could not connect to bunker.",
                    error="connection_failed",
                )

            from nostr_sdk import EventBuilder, Kind

            tags = []
            if reply_to:
                tags.append(["e", reply_to, "", "reply"])

            event = EventBuilder(Kind(1), content)
            event_signed = cast(Any, event).to_event(cast(Any, client)._keys.public_key())
            signed = await client.sign_event(cast(Any, event_signed).to_json())

            from nostr_sdk import Event

            evt = Event.from_json(signed or "")

            if not signed:
                return SkillResult(
                    success=False,
                    message="Permission denied. Could not sign event. Please try again.",
                    error="permission_denied",
                )

            await cast(Any, client).publish(evt)
            await cast(Any, client).disconnect()

            return SkillResult(
                success=True,
                message="Note posted! Done!",
                data={"confirmed": True},
            )

        except Exception as e:
            return SkillResult(
                success=False,
                message=f"Error posting note: {str(e)}",
                error=str(e),
            )

    async def _send_via_bot_keys(self, content: str, reply_to: str) -> SkillResult:
        from nostr_sdk import Client, EventBuilder, Keys, Kind

        nsec = Config.load().get("agent.nsec")
        relays = Config.load().get("network.relays", [])

        if isinstance(relays, str):
            relays = [relays]

        if not nsec:
            return SkillResult(
                success=False,
                message="No signing key configured.",
                error="no_keys",
            )

        try:
            keys = Keys.parse(nsec)

            tags = []
            if reply_to:
                tags.append(["e", reply_to, "", "reply"])

            event = EventBuilder(Kind(1), content, tags).to_event(keys.public_key())
            keys.sign_event(event)

            client = Client()
            for relay in relays:
                try:
                    await client.add_relay(relay)
                except Exception:
                    pass

            await client.connect()
            await client.send_event(event)
            await client.disconnect()

            return SkillResult(
                success=True,
                message="Note posted! Done!",
                data={"confirmed": True},
            )

        except Exception as e:
            return SkillResult(
                success=False,
                message=f"Error posting note: {str(e)}",
                error=str(e),
            )


_reply_dm_skill: ReplyToDMSkill | None = None
_post_note_skill: PostNoteSkill | None = None


def get_reply_dm_skill() -> ReplyToDMSkill:
    global _reply_dm_skill
    if _reply_dm_skill is None:
        _reply_dm_skill = ReplyToDMSkill()
    return _reply_dm_skill


def get_post_note_skill() -> PostNoteSkill:
    global _post_note_skill
    if _post_note_skill is None:
        _post_note_skill = PostNoteSkill()
    return _post_note_skill
