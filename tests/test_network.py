"""Tests for Dumclaw network module."""

import tempfile
from pathlib import Path

from dumclaw.network.keys import NostrKeypair


class TestNostrKeypair:
    """Tests for NostrKeypair."""

    def test_generate_new_keypair(self):
        keys = NostrKeypair.generate()
        assert keys.npub is not None
        assert len(keys.npub) == 64

    def test_public_key_is_hex(self):
        keys = NostrKeypair.generate()
        assert all(c in "0123456789abcdef" for c in keys.npub.lower())

    def test_from_nsec(self):
        keys = NostrKeypair.generate()
        nsec = keys.nsec
        restored = NostrKeypair.from_nsec(nsec)
        assert restored.npub == keys.npub


class TestKeySerialization:
    """Tests for key serialization."""

    def test_save_and_load(self):
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            path = Path(f.name)

        keys = NostrKeypair.generate()
        keys.save(str(path))

        loaded = NostrKeypair.load(str(path))
        assert loaded.npub == keys.npub

        path.unlink(missing_ok=True)
