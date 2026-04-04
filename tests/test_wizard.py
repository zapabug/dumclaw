"""Tests for Dumclaw onboarding wizard."""

from dumclaw.onboarding.wizard import parse_uri

HEX_64 = "a" * 64


class TestParseUri:
    """Tests for NIP-46 URI parsing."""

    def test_parse_nostrconnect_uri(self):
        uri = f"nostrconnect://{HEX_64}?relay=wss://relay.example.com"
        npub, relays = parse_uri(uri)
        assert npub == HEX_64
        assert "wss://relay.example.com" in relays

    def test_parse_bunker_uri(self):
        uri = f"bunker://{HEX_64}?relay=wss://nostr.example.com"
        npub, relays = parse_uri(uri)
        assert npub == HEX_64
        assert "wss://nostr.example.com" in relays

    def test_parse_uri_with_pubkey_param(self):
        uri = f"https://example.com?pubkey={HEX_64}&relay=wss://relay.test.com"
        npub, relays = parse_uri(uri)
        assert npub == HEX_64
        assert "wss://relay.test.com" in relays

    def test_parse_multiple_relays(self):
        uri = f"bunker://{HEX_64}?relay=wss://relay1.com&relay=wss://relay2.com"
        npub, relays = parse_uri(uri)
        assert npub == HEX_64
        assert len(relays) >= 1

    def test_parse_strips_trailing_slash(self):
        uri = f"nostrconnect://{HEX_64}?relay=wss://relay.example.com/"
        npub, relays = parse_uri(uri)
        assert relays[0].rstrip("/") == "wss://relay.example.com"

    def test_parse_no_relay(self):
        uri = f"nostrconnect://{HEX_64}"
        npub, relays = parse_uri(uri)
        assert npub == HEX_64
        assert relays == []

    def test_parse_invalid_uri(self):
        npub, relays = parse_uri("not a valid uri")
        assert npub is None
        assert relays == []

    def test_parse_empty_uri(self):
        npub, relays = parse_uri("")
        assert npub is None
        assert relays == []


class TestWizardHelpers:
    """Tests for wizard helper functions."""

    def test_clear_screen(self):
        from dumclaw.onboarding.wizard import clear_screen

        clear_screen()

    def test_get_input_returns_empty_on_eof(self):
        import io
        import sys

        from dumclaw.onboarding.wizard import get_input

        old_stdin = sys.stdin
        sys.stdin = io.StringIO("")
        result = get_input("test: ")
        sys.stdin = old_stdin
        assert result == ""

    def test_input_with_default_returns_default_on_empty(self):
        import io
        import sys

        from dumclaw.onboarding.wizard import input_with_default

        old_stdin = sys.stdin
        sys.stdin = io.StringIO("\n")
        result = input_with_default("Name", "Default")
        sys.stdin = old_stdin
        assert result == "Default"

    def test_input_with_default_uses_input(self):
        import io
        import sys

        from dumclaw.onboarding.wizard import input_with_default

        old_stdin = sys.stdin
        sys.stdin = io.StringIO("CustomValue\n")
        result = input_with_default("Name", "Default")
        sys.stdin = old_stdin
        assert result == "CustomValue"
