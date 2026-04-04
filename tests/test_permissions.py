"""Tests for Dumclaw permission system (following DELTA patterns)."""

import pytest

from dumclaw.security.permissions import (
    PermissionCheck,
    PermissionGuard,
    PermissionLevel,
    check_skill_permission,
    is_skill_blocked,
    needs_skill_confirmation,
    unlock_memory,
    lock_memory,
)


class TestPermissionLevels:
    def test_blocked_level(self):
        assert PermissionLevel.BLOCKED.value == "blocked"

    def test_confirm_level(self):
        assert PermissionLevel.CONFIRM.value == "confirm"

    def test_allow_level(self):
        assert PermissionLevel.ALLOW.value == "allow"


class TestNpubBasedPermissions:
    """Tests for npub-based permission system."""

    def test_guard_checks_npub_allowlist(self):
        from dumclaw.config import Config

        config = Config()
        config.set("security.allowed_npubs", ["npub1", "npub2"])
        guard = PermissionGuard(config)

        assert guard.is_npub_allowed("npub1") is True
        assert guard.is_npub_allowed("npub3") is False

    def test_guard_without_config_allows_any(self):
        guard = PermissionGuard()
        assert guard.is_npub_allowed("any_npub") is True

    def test_admin_skills_blocked_for_non_admin(self):
        from dumclaw.config import Config

        config = Config()
        config.set("security.admin_npub", "admin_npub")
        config.set("security.allowed_npubs", ["admin_npub", "user_npub"])
        guard = PermissionGuard(config)

        result = guard.check_skill_for_npub("set_admin_npub", "user_npub")
        assert result.level == PermissionLevel.BLOCKED

    def test_admin_skills_allowed_for_admin(self):
        from dumclaw.config import Config

        config = Config()
        config.set("security.admin_npub", "admin_npub")
        guard = PermissionGuard(config)

        result = guard.check_skill_for_npub("set_admin_npub", "admin_npub")
        assert result.level == PermissionLevel.ALLOW


class TestMemoryPermissions:
    def test_memory_blocked_when_locked(self):
        from dumclaw.config import Config

        config = Config()
        config.set("security.allowed_npubs", ["npub1"])
        guard = PermissionGuard(config)

        lock_memory()
        result = guard.check_memory_access("npub1")
        assert result.level == PermissionLevel.BLOCKED

    def test_memory_allowed_when_unlocked(self):
        from dumclaw.config import Config

        config = Config()
        config.set("security.allowed_npubs", ["npub1"])
        guard = PermissionGuard(config)

        unlock_memory("npub1")
        result = guard.check_memory_access("npub1")
        assert result.level == PermissionLevel.ALLOW

    def test_memory_skills_require_unlock(self):
        from dumclaw.config import Config

        config = Config()
        config.set("security.allowed_npubs", ["npub1"])
        guard = PermissionGuard(config)

        lock_memory()
        result = guard.check_skill_for_npub("memory_search", "npub1")
        assert result.level == PermissionLevel.BLOCKED

    def test_other_skills_work_without_unlock(self):
        from dumclaw.config import Config

        config = Config()
        config.set("security.allowed_npubs", ["npub1"])
        guard = PermissionGuard(config)

        lock_memory()
        result = guard.check_skill_for_npub("send_dm", "npub1")
        assert result.level == PermissionLevel.ALLOW


class TestSigningMode:
    def test_default_mode_is_local_keys(self):
        guard = PermissionGuard()
        assert guard.get_signing_mode().value == "local_keys"

    def test_nip46_mode_detection(self):
        from dumclaw.config import Config

        config = Config()
        config.set("signing.mode", "nip46")
        guard = PermissionGuard(config)
        assert guard.is_nip46_mode() is True


class TestGlobalFunctions:
    def test_check_skill_permission(self):
        lock_memory()
        result = check_skill_permission("send_dm")
        assert result.level == PermissionLevel.ALLOW

    def test_is_skill_blocked(self):
        from dumclaw.config import Config

        config = Config()
        config.set("security.admin_npub", "admin_npub")
        config.set("security.allowed_npubs", ["admin_npub", "user_npub"])
        guard = PermissionGuard(config)

        result = guard.check_skill_for_npub("set_admin_npub", "user_npub")
        assert result.level == PermissionLevel.BLOCKED

        result = guard.check_skill_for_npub("send_dm", "user_npub")
        assert result.level == PermissionLevel.ALLOW
