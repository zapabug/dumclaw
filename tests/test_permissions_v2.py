"""Tests for Dumclaw Permission System."""

import pytest

from dumclaw.security.permissions import (
    PermissionLevel,
    SigningMode,
    PermissionGuard,
    PermissionCheck,
    MemoryUnlockState,
    unlock_memory,
    lock_memory,
    is_memory_unlocked,
    get_permission_guard,
    reset_permission_guard,
)


class TestMemoryUnlockState:
    def test_lock_unlock(self):
        state = MemoryUnlockState()
        assert state.is_unlocked is False

        state.unlock("npub1...")
        assert state.is_unlocked is True
        assert state.unlocked_by == "npub1..."

        state.lock()
        assert state.is_unlocked is False

    def test_global_functions(self):
        lock_memory()
        assert is_memory_unlocked() is False

        unlock_memory("npub1")
        assert is_memory_unlocked() is True

        lock_memory()
        assert is_memory_unlocked() is False


class TestPermissionGuard:
    def test_signing_mode_local(self):
        guard = get_permission_guard()
        assert guard.get_signing_mode() == SigningMode.LOCAL_KEYS

    def test_signing_mode_nip46(self):
        from dumclaw.config import Config

        config = Config()
        config.set("signing.mode", "nip46")
        guard = get_permission_guard(config)
        assert guard.is_nip46_mode() is True

    def test_npub_allowlist_empty_allows(self):
        guard = get_permission_guard()
        assert guard.is_npub_allowed("any_npub") is True

    def test_npub_allowlist_blocks(self):
        from dumclaw.config import Config

        config = Config()
        config.set("security.allowed_npubs", ["npub1", "npub2"])
        guard = get_permission_guard(config)
        assert guard.is_npub_allowed("npub1") is True
        assert guard.is_npub_allowed("npub2") is True
        assert guard.is_npub_allowed("npub3") is False

    def test_admin_npub(self):
        from dumclaw.config import Config

        config = Config()
        config.set("security.admin_npub", "admin_npub")
        guard = get_permission_guard(config)
        assert guard.is_npub_admin("admin_npub") is True
        assert guard.is_npub_admin("other_npub") is False

    def test_memory_blocked_when_locked(self):
        from dumclaw.config import Config

        config = Config()
        guard = get_permission_guard(config)

        lock_memory()
        result = guard.check_memory_access("any_npub")
        assert result.level == PermissionLevel.BLOCKED
        assert result.allowed is False

    def test_memory_allowed_when_unlocked(self):
        from dumclaw.config import Config

        config = Config()
        guard = get_permission_guard(config)

        unlock_memory("npub1")
        result = guard.check_memory_access("npub1")
        assert result.level == PermissionLevel.ALLOW
        assert result.allowed is True

    def test_memory_blocks_unknown_npub(self):
        from dumclaw.config import Config

        config = Config()
        config.set("security.allowed_npubs", ["npub1"])
        guard = get_permission_guard(config)

        unlock_memory("npub2")
        result = guard.check_memory_access("npub2")
        assert result.level == PermissionLevel.BLOCKED

    def test_admin_skills_blocked_for_non_admin(self):
        from dumclaw.config import Config

        config = Config()
        config.set("security.admin_npub", "admin_npub")
        config.set("security.allowed_npubs", ["admin_npub", "user_npub"])
        guard = get_permission_guard(config)

        result = guard.check_skill_for_npub("set_admin_npub", "user_npub")
        assert result.level == PermissionLevel.BLOCKED

    def test_admin_skills_allowed_for_admin(self):
        from dumclaw.config import Config

        config = Config()
        config.set("security.admin_npub", "admin_npub")
        guard = get_permission_guard(config)

        result = guard.check_skill_for_npub("set_admin_npub", "admin_npub")
        assert result.level == PermissionLevel.ALLOW

    def test_memory_skills_require_unlock(self):
        from dumclaw.config import Config

        config = Config()
        config.set("security.allowed_npubs", ["npub1"])
        guard = get_permission_guard(config)

        lock_memory()
        result = guard.check_skill_for_npub("memory_search", "npub1")
        assert result.level == PermissionLevel.BLOCKED

    def test_other_skills_allowed_without_unlock(self):
        from dumclaw.config import Config

        config = Config()
        config.set("security.allowed_npubs", ["npub1"])
        guard = get_permission_guard(config)

        lock_memory()
        result = guard.check_skill_for_npub("system_status", "npub1")
        assert result.level == PermissionLevel.ALLOW


class TestPermissionCheck:
    def test_blocked_check(self):
        check = PermissionCheck(
            level=PermissionLevel.BLOCKED,
            skill_name="set_admin_npub",
            reason="admin only",
            allowed=False,
        )
        assert check.level == PermissionLevel.BLOCKED
        assert check.allowed is False

    def test_allow_check(self):
        check = PermissionCheck(
            level=PermissionLevel.ALLOW,
            skill_name="system_status",
            reason="allowed",
            allowed=True,
        )
        assert check.level == PermissionLevel.ALLOW
        assert check.allowed is True
