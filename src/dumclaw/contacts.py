"""
Dumclaw Contacts Module

Manages contacts from Kind 3 events and handles DM access control.

Contacts are fetched from the admin's Kind 3 contact list and stored
in contacts.json. DMs can only be sent to contacts in this list.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

from nostr_sdk import Client, Kind, PublicKey


@dataclass
class Contact:
    """A Nostr contact."""

    pubkey: str
    relay: str | None = None
    alias: str | None = None


@dataclass
class ContactsManager:
    """
    Manages contacts from Kind 3 events.

    Contacts are fetched from the admin's Kind 3 event and cached
    in contacts.json for fast lookup.
    """

    contacts_file: Path = field(default_factory=lambda: Path.home() / ".dumclaw" / "contacts.json")
    _contacts: dict[str, Contact] = field(default_factory=dict)
    _name_index: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.contacts_file.parent.mkdir(parents=True, exist_ok=True)
        self._load_cache()

    def _load_cache(self) -> None:
        """Load contacts from cache file."""
        if self.contacts_file.exists():
            try:
                with open(self.contacts_file) as f:
                    data = json.load(f)
                    for pubkey, contact_data in data.items():
                        contact = Contact(
                            pubkey=pubkey,
                            relay=contact_data.get("relay"),
                            alias=contact_data.get("alias"),
                        )
                        self._contacts[pubkey] = contact
                        if contact.alias:
                            self._name_index[contact.alias.lower()] = pubkey
            except Exception as e:
                print(f"Error loading contacts cache: {e}")

    def _save_cache(self) -> None:
        """Save contacts to cache file."""
        data = {
            pubkey: {
                "relay": contact.relay,
                "alias": contact.alias,
            }
            for pubkey, contact in self._contacts.items()
        }
        with open(self.contacts_file, "w") as f:
            json.dump(data, f, indent=2)

    async def fetch_contacts(self, admin_pubkey: str, relays: list[str]) -> list[Contact]:
        """
        Fetch contacts from admin's Kind 3 event.

        Args:
            admin_pubkey: The admin's public key (hex or npub)
            relays: List of relay URLs to fetch from

        Returns:
            List of contacts from the Kind 3 event
        """
        try:
            # Parse pubkey
            if admin_pubkey.startswith("npub"):
                admin_pk = PublicKey.parse(admin_pubkey)
            else:
                admin_pk = PublicKey.parse(admin_pubkey)

            # Connect to relays
            client = Client()
            for relay_url in relays:
                try:
                    await client.add_relay(relay_url)
                except Exception:
                    pass

            await client.connect()

            # Fetch Kind 3 events for admin
            events = await cast(Any, client).fetch_events([[admin_pk], [Kind(3)]], None)

            contacts = []

            for event in events:
                # Parse Kind 3 content (following NIP-02)
                # Format: ["p", <pubkey>, <relay>, <alias>]
                for tag in event.tags():
                    parts = cast(list[str], tag.as_vec())
                    if parts and parts[0] == "p":
                        pubkey: str | None = parts[1] if len(parts) > 1 else None
                        relay: str | None = parts[2] if len(parts) > 2 else None
                        alias: str | None = parts[3] if len(parts) > 3 else None

                        if pubkey:
                            contact = Contact(pubkey=pubkey, relay=relay, alias=alias)
                            self._contacts[pubkey] = contact
                            if alias:
                                self._name_index[alias.lower()] = pubkey
                            contacts.append(contact)

            await client.disconnect()

            # Save to cache
            self._save_cache()

            return contacts

        except Exception as e:
            print(f"Error fetching contacts: {e}")
            return list(self._contacts.values())

    def lookup(self, identifier: str) -> Contact | None:
        """
        Look up a contact by pubkey or alias.

        Args:
            identifier: Pubkey (hex or npub) or alias

        Returns:
            Contact if found, None otherwise
        """
        # Try as-is (hex pubkey)
        if identifier in self._contacts:
            return self._contacts[identifier]

        # Try npub (convert and lookup)
        try:
            if identifier.startswith("npub"):
                pk = PublicKey.parse(identifier)
                hex_pk = pk.to_hex()
                if hex_pk in self._contacts:
                    return self._contacts[hex_pk]
        except Exception:
            pass

        # Try as alias
        alias_lower = identifier.lower()
        if alias_lower in self._name_index:
            pubkey = self._name_index[alias_lower]
            return self._contacts.get(pubkey)

        return None

    def get_pubkey(self, identifier: str) -> str | None:
        """
        Get pubkey from identifier (pubkey or alias).

        Args:
            identifier: Pubkey or alias

        Returns:
            Pubkey hex if found, None otherwise
        """
        contact = self.lookup(identifier)
        return contact.pubkey if contact else None

    def is_contact(self, identifier: str) -> bool:
        """Check if identifier is a known contact."""
        return self.lookup(identifier) is not None

    def get_all(self) -> list[Contact]:
        """Get all contacts."""
        return list(self._contacts.values())

    def count(self) -> int:
        """Get number of contacts."""
        return len(self._contacts)

    def get_admin_npub(self) -> str | None:
        """Get admin npub from config."""
        from dumclaw.config import Config

        config = Config.load()
        return cast(str | None, config.get("security.admin_npub"))

    def get_relays(self) -> list[str]:
        """Get relays from config."""
        from dumclaw.config import Config

        config = Config.load()
        relays = config.get("network.relays", [])
        if isinstance(relays, str):
            relays = [relays]
        return relays or ["wss://relay.snort.social"]

    async def sync(self) -> bool:
        """
        Sync contacts from admin's Kind 3 event.

        Returns:
            True if sync successful, False otherwise
        """
        admin_npub = self.get_admin_npub()
        if not admin_npub:
            return False

        relays = self.get_relays()
        contacts = await self.fetch_contacts(admin_npub, relays)
        return len(contacts) > 0 or len(self._contacts) > 0


def get_contacts_manager() -> ContactsManager:
    """Get singleton contacts manager instance."""
    global _contacts_manager
    if _contacts_manager is None:
        _contacts_manager = ContactsManager()
    return _contacts_manager


_contacts_manager: ContactsManager | None = None
