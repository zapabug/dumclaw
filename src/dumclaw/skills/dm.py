"""
Dumclaw DM Skill

Send encrypted DMs to Nostr contacts.

Rules:
- DMs can only be sent to contacts from contacts.json
- If no recipient specified, DM goes to admin_npub
- If recipient not in contacts, returns error
- Failed DMs are queued for retry
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, cast

from ..config import Config
from ..contacts import get_contacts_manager
from .base import BaseSkill, SkillResult, SkillScope

PENDING_DMS_FILE = Path.home() / ".dumclaw" / "pending_dms.json"


class DMSkill(BaseSkill):
    """Skill for sending encrypted DMs."""

    @property
    def name(self) -> str:
        return "send_dm"

    @property
    def description(self) -> str:
        return (
            "Send an encrypted DM to a Nostr contact. "
            "If no recipient is specified, the DM is sent to the admin. "
            "The recipient must be in your contacts list."
        )

    def get_parameters(self) -> dict[str, Any]:
        return {
            "message": {
                "type": "string",
                "description": "The message content to send",
            },
            "recipient": {
                "type": "string",
                "description": "Optional recipient name or pubkey. If not specified, sends to admin.",
            },
        }

    def get_required_params(self) -> list[str]:
        return ["message"]

    @property
    def scope(self) -> SkillScope:
        return SkillScope(
            modes={"agent", "pro"},
            category="nostr",
            cli_enabled=False,
        )

    def _get_admin_npub(self) -> str | None:
        """Get admin npub from config."""
        config = Config.load()
        return cast(str | None, config.get("security.admin_npub"))

    def _get_pending_dms(self) -> list[dict[str, Any]]:
        """Load pending DMs."""
        if PENDING_DMS_FILE.exists():
            try:
                with open(PENDING_DMS_FILE) as f:
                    return cast(list[dict[str, Any]], json.load(f))
            except Exception:
                pass
        return []

    def _save_pending_dms(self, dms: list[dict[str, Any]]) -> None:
        """Save pending DMs."""
        PENDING_DMS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(PENDING_DMS_FILE, "w") as f:
            json.dump(dms, f, indent=2)

    def _queue_dm(self, recipient: str, message: str) -> SkillResult:
        """Queue a DM for later retry."""
        pending = self._get_pending_dms()
        pending.append(
            {
                "recipient": recipient,
                "message": message,
                "timestamp": datetime.now().isoformat(),
                "attempts": 0,
            }
        )
        self._save_pending_dms(pending)
        return SkillResult(
            success=True,
            message="DM queued for retry. Will send when connection is available.",
        )

    async def _resolve_recipient(
        self, recipient: str | None
    ) -> tuple[str | None, SkillResult | None]:
        """
        Resolve recipient to pubkey.

        Returns:
            Tuple of (pubkey, error_result)
            If pubkey is None, error_result contains the error
        """
        contacts = get_contacts_manager()

        admin_npub = self._get_admin_npub()

        if not recipient:
            if not admin_npub:
                return None, SkillResult(
                    success=False,
                    message="No admin_npub configured. Please set one first.",
                    error="admin_not_set",
                )
            try:
                from nostr_sdk import PublicKey

                if admin_npub.startswith("npub"):
                    return PublicKey.parse(admin_npub).to_hex(), None
                return admin_npub, None
            except Exception:
                return admin_npub, None

        pubkey = contacts.get_pubkey(recipient)
        if not pubkey:
            await contacts.sync()
            pubkey = contacts.get_pubkey(recipient)

        if not pubkey:
            return None, SkillResult(
                success=False,
                message=f"Recipient '{recipient}' not found in contacts. "
                "Add them via Kind 3 contact list first.",
                error="recipient_not_found",
            )

        return pubkey, None

    async def _send_via_nip46(self, recipient: str, message: str) -> SkillResult:
        """Send DM via NIP-46 bunker."""
        from ..network.nip46_client import connect_to_bunker

        config = Config.load()
        bunker_pubkey = config.get("signing.bunker_pubkey")
        secret = config.get("signing.bunker_secret")
        relays = config.get("network.relays", [])

        if isinstance(relays, str):
            relays = [relays]

        if not bunker_pubkey:
            return SkillResult(
                success=False,
                message="No bunker configured. Use bot_keys mode instead.",
                error="no_bunker",
            )

        try:
            client = await connect_to_bunker(
                bunker_pubkey=bunker_pubkey,
                passphrase=secret,
                relays=relays,
            )

            if not client:
                return self._queue_dm(recipient, message)

            success = await client.send_dm(recipient, message)
            await cast(Any, client).disconnect()

            if success:
                return SkillResult(
                    success=True,
                    message=f"DM sent successfully to {recipient}",
                )
            return SkillResult(
                success=False,
                message="Permission denied. Could not send DM. Please try again.",
                error="permission_denied",
            )

        except Exception as e:
            print(f"NIP-46 send error: {e}")
            return SkillResult(
                success=False,
                message=f"Failed to send DM: {str(e)}",
                error="send_failed",
            )

    async def _send_via_bot_keys(self, recipient: str, message: str) -> SkillResult:
        """Send DM via local bot keys."""
        from nostr_sdk import Client, Event, Keys, Kind, PublicKey, nip04_encrypt

        config = Config.load()
        nsec = config.get("agent.nsec")
        relays = config.get("network.relays", [])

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
            recipient_pk = PublicKey.parse(recipient)

            encrypted = nip04_encrypt(keys.secret_key(), recipient_pk, message)

            event = Event(
                pubkey=keys.public_key().to_hex(),
                kind=Kind(4),
                tags=[["p", recipient_pk.to_hex()]],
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
                message=f"DM sent successfully to {recipient}",
            )

        except Exception as e:
            print(f"Bot keys send error: {e}")
            return self._queue_dm(recipient, message)

    async def execute(self, **kwargs: Any) -> SkillResult:
        """
        Send a DM.

        Args:
            message: The message to send (required)
            recipient: Recipient name (optional, defaults to admin)

        Returns:
            SkillResult with success status
        """
        message = kwargs.get("message")
        recipient = kwargs.get("recipient")

        if not message:
            return SkillResult(
                success=False,
                message="Message is required. Hint: Provide a message to send.",
                error="missing_message",
            )

        admin_npub = self._get_admin_npub()
        if not admin_npub:
            return SkillResult(
                success=False,
                message="Admin npub not set. Hint: Tell me your npub to set it as admin.",
                error="admin_not_set",
            )

        contacts = get_contacts_manager()
        await contacts.sync()

        if not recipient:
            recipient = admin_npub

        resolved_recipient, error = await self._resolve_recipient(recipient)
        if error:
            return error

        if resolved_recipient is None:
            return SkillResult(
                success=False,
                message="Could not resolve recipient",
                error="resolution_failed",
            )

        config = Config.load()
        signing_mode = config.get("signing.mode", "bot_keys")

        recipient_for_send = resolved_recipient
        if signing_mode == "nip46":
            result = await self._send_via_nip46(recipient_for_send, message)
        else:
            result = await self._send_via_bot_keys(recipient_for_send, message)

        if result.success:
            contact = contacts.lookup(recipient_for_send)
            name = (
                contact.alias if contact and contact.alias else f"npub...{recipient_for_send[-6:]}"
            )
            result.message = (
                f"DM sent to {name}. Done! Hint: Check your Nostr client for the message."
            )
            result.data = {"confirmed": True}

        return result

    async def retry_pending(self) -> int:
        """
        Retry sending pending DMs.

        Returns:
            Number of DMs successfully sent
        """
        pending = self._get_pending_dms()
        if not pending:
            return 0

        sent = 0
        remaining = []

        for dm in pending:
            dm["attempts"] = dm.get("attempts", 0) + 1

            if dm["attempts"] > 10:
                continue

            recipient = dm.get("recipient")
            message = dm.get("message")

            if not recipient or not message:
                continue

            config = Config.load()
            signing_mode = config.get("signing.mode", "bot_keys")

            if signing_mode == "nip46":
                result = await self._send_via_nip46(recipient, message)
            else:
                result = await self._send_via_bot_keys(recipient, message)

            if result.success:
                sent += 1
            else:
                remaining.append(dm)

        self._save_pending_dms(remaining)
        return sent


def get_dm_skill() -> DMSkill:
    """Get DM skill instance."""
    return DMSkill()
