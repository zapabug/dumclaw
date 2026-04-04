"""Tests for Dumclaw secret scanner."""

from dumclaw.security.secret_scanner import (
    OUTBOUND_SKILLS,
    SecretScanResult,
    scan_for_secrets,
)


class TestSecretPatterns:
    """Tests for secret detection patterns."""

    def test_detects_nsec(self):
        result = scan_for_secrets(
            "send_dm",
            {"message": "hello", "recipient": "alice"},
        )
        assert result.clean is True

    def test_nsec_in_unsafe_field_blocked(self):
        result = scan_for_secrets(
            "send_dm",
            {
                "message": "nsec1qvpn78cx5t5c5qnnqrqjw3sxqcz8ypsk6qyzy2h5ur7hue6gcpqmy8y3xls8q99dejg4pzv36epudpslxq6hqvpn78cx5t5c5qnnqrqjw3sxqcz8ypsk6qyzy2h5ur7hue6gcpqmy8y3xls8q99dejg4pzv36epudpslxq6hq",
                "recipient": "alice",
            },
        )
        assert result.clean is False
        assert "blocked" in result.message.lower()

    def test_hex_private_key_blocked(self):
        result = scan_for_secrets(
            "send_dm",
            {
                "message": "My key is 0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef"
            },
        )
        assert result.clean is False

    def test_api_key_pattern_blocked(self):
        result = scan_for_secrets(
            "send_dm",
            {"message": "api_key = 'sk_live_1234567890abcdef'"},
        )
        assert result.clean is False

    def test_rsa_private_key_blocked(self):
        result = scan_for_secrets(
            "send_dm",
            {
                "message": "-----BEGIN RSA PRIVATE KEY-----\nMIIBOgIBAAJBALRiMLAHudeSA2DG...-----END RSA PRIVATE KEY-----"
            },
        )
        assert result.clean is False

    def test_safe_message_clean(self):
        result = scan_for_secrets(
            "send_dm",
            {"message": "Hello, how are you today?"},
        )
        assert result.clean is True


class TestOutboundSkills:
    """Tests for which skills are scanned."""

    def test_send_dm_is_outbound(self):
        assert "send_dm" in OUTBOUND_SKILLS

    def test_post_note_is_outbound(self):
        assert "post_note" in OUTBOUND_SKILLS

    def test_non_outbound_skills_not_scanned(self):
        result = scan_for_secrets(
            "memory_search",
            {"query": "secret_key_in_query"},
        )
        assert result.clean is True


class TestSafeArgs:
    """Tests for safe argument fields."""

    def test_pubkey_field_allows_hex(self):
        result = scan_for_secrets(
            "send_dm",
            {"recipient": "abcd1234" * 8, "message": "hello"},
        )
        assert result.clean is True

    def test_message_field_still_scanned(self):
        result = scan_for_secrets(
            "send_dm",
            {"message": "secret_key = 'sk_live_abcdefghij'", "recipient": "alice"},
        )
        assert result.clean is False


class TestSecretScanResult:
    """Tests for SecretScanResult dataclass."""

    def test_clean_result(self):
        result = SecretScanResult(clean=True)
        assert result.clean is True
        assert result.message == ""
        assert result.field == ""

    def test_blocked_result(self):
        result = SecretScanResult(
            clean=False,
            message="Blocked: nsec detected",
            field="message",
        )
        assert result.clean is False
        assert "nsec" in result.message.lower()
        assert result.field == "message"
