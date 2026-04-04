"""
Permission System for Dumclaw.

Features:
- NIP-46 vs local key mode detection
- npub allowlist check
- Permission scopes per npub
- Memory unlock state
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..config import Config


class PermissionLevel(Enum):
    BLOCKED = "blocked"
    CONFIRM = "confirm"
    ALLOW = "allow"


class SigningMode(Enum):
    NIP46 = "nip46"
    LOCAL_KEYS = "local_keys"


@dataclass
class PermissionScope:
    skills: list[str] = field(default_factory=list)
    memory_access: bool = False
    dm_send: bool = False
    post_note: bool = False


@dataclass
class NpubPermissions:
    npub: str
    scope: PermissionScope
    is_admin: bool = False
    is_owner: bool = False


@dataclass
class PermissionCheck:
    level: PermissionLevel
    skill_name: str
    reason: str = ""
    allowed: bool = False


class MemoryUnlockState:
    def __init__(self) -> None:
        self._unlocked: bool = False
        self._unlocked_by: str | None = None

    def unlock(self, npub: str | None = None) -> None:
        self._unlocked = True
        self._unlocked_by = npub

    def lock(self) -> None:
        self._unlocked = False
        self._unlocked_by = None

    @property
    def is_unlocked(self) -> bool:
        return self._unlocked

    @property
    def unlocked_by(self) -> str | None:
        return self._unlocked_by


_MEMORY_UNLOCK: MemoryUnlockState = MemoryUnlockState()


def unlock_memory(npub: str | None = None) -> None:
    _MEMORY_UNLOCK.unlock(npub)


def lock_memory() -> None:
    _MEMORY_UNLOCK.lock()


def is_memory_unlocked() -> bool:
    return _MEMORY_UNLOCK.is_unlocked


def get_memory_unlocker() -> str | None:
    return _MEMORY_UNLOCK.unlocked_by


class PermissionGuard:
    def __init__(
        self,
        config: Config | None = None,
    ):
        self._config = config

    def get_signing_mode(self) -> SigningMode:
        if self._config:
            mode = self._config.get("signing.mode", "bot_keys")
            if mode == "nip46":
                return SigningMode.NIP46
        return SigningMode.LOCAL_KEYS

    def is_nip46_mode(self) -> bool:
        return self.get_signing_mode() == SigningMode.NIP46

    def is_local_keys_mode(self) -> bool:
        return self.get_signing_mode() == SigningMode.LOCAL_KEYS

    def get_allowed_npubs(self) -> list[str]:
        if self._config:
            result = self._config.get("security.allowed_npubs", [])
            if isinstance(result, list):
                return result
        return []

    def get_admin_npub(self) -> str | None:
        if self._config:
            result = self._config.get("security.admin_npub")
            if isinstance(result, str):
                return result
        return None

    def get_owner_npub(self) -> str | None:
        if self._config:
            result = self._config.get("security.owner_npub")
            if isinstance(result, str):
                return result
        return None

    def is_npub_allowed(self, npub: str) -> bool:
        if not npub:
            return False
        allowed = self.get_allowed_npubs()
        if not allowed:
            return True
        return npub in allowed

    def is_npub_admin(self, npub: str) -> bool:
        admin = self.get_admin_npub()
        return bool(admin and npub == admin)

    def is_npub_owner(self, npub: str) -> bool:
        owner = self.get_owner_npub()
        return bool(owner and npub == owner)

    def check_memory_access(self, npub: str) -> PermissionCheck:
        if not self.is_npub_allowed(npub):
            return PermissionCheck(
                level=PermissionLevel.BLOCKED,
                skill_name="memory_access",
                reason="npub not in allowlist",
                allowed=False,
            )

        if not is_memory_unlocked():
            return PermissionCheck(
                level=PermissionLevel.BLOCKED,
                skill_name="memory_access",
                reason="memory is locked - press unlock button",
                allowed=False,
            )

        return PermissionCheck(
            level=PermissionLevel.ALLOW,
            skill_name="memory_access",
            reason="memory unlocked",
            allowed=True,
        )

    def check(self, skill_name: str) -> PermissionCheck:
        return self.check_skill_for_npub(skill_name, "")

    def is_blocked(self, skill_name: str) -> bool:
        return self.check_skill_for_npub(skill_name, "").level == PermissionLevel.BLOCKED

    def needs_confirmation(self, skill_name: str) -> bool:
        return self.check_skill_for_npub(skill_name, "").level == PermissionLevel.CONFIRM

    def check_skill_for_npub(self, skill_name: str, npub: str) -> PermissionCheck:
        if not npub:
            return PermissionCheck(
                level=PermissionLevel.ALLOW,
                skill_name=skill_name,
                reason="no npub provided, allowing",
                allowed=True,
            )

        if not self.is_npub_allowed(npub):
            return PermissionCheck(
                level=PermissionLevel.BLOCKED,
                skill_name=skill_name,
                reason="npub not in allowlist",
                allowed=False,
            )

        admin = self.get_admin_npub()
        owner = self.get_owner_npub()

        blocked_skills = {"set_admin_npub", "modify_config", "remove_allowed_npub"}
        if npub != admin and npub != owner:
            if skill_name in blocked_skills:
                return PermissionCheck(
                    level=PermissionLevel.BLOCKED,
                    skill_name=skill_name,
                    reason="admin only skill",
                    allowed=False,
                )

        memory_skills = {"memory_search", "memory_stats", "memory_store"}
        if skill_name in memory_skills:
            return self.check_memory_access(npub)

        return PermissionCheck(
            level=PermissionLevel.ALLOW,
            skill_name=skill_name,
            reason="allowed",
            allowed=True,
        )


_PERMISSION_GUARD: PermissionGuard | None = None


def get_permission_guard(config: Config | None = None) -> PermissionGuard:
    global _PERMISSION_GUARD
    if _PERMISSION_GUARD is None or config is not None:
        _PERMISSION_GUARD = PermissionGuard(config)
    return _PERMISSION_GUARD


def reset_permission_guard() -> None:
    global _PERMISSION_GUARD
    _PERMISSION_GUARD = None


_PERMISSION_GUARD = PermissionGuard()


def check_skill_permission(skill_name: str) -> PermissionCheck:
    guard = _PERMISSION_GUARD or PermissionGuard()
    return guard.check_skill_for_npub(skill_name, "")


def is_skill_blocked(skill_name: str) -> bool:
    guard = _PERMISSION_GUARD or PermissionGuard()
    return guard.check_skill_for_npub(skill_name, "").level == PermissionLevel.BLOCKED


def needs_skill_confirmation(skill_name: str) -> bool:
    guard = _PERMISSION_GUARD or PermissionGuard()
    return guard.check_skill_for_npub(skill_name, "").level == PermissionLevel.CONFIRM


def confirm_skill(skill_name: str) -> None:
    pass
