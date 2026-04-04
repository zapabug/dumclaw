"""Tests for Dumclaw config module."""

import tempfile
from pathlib import Path

import pytest

from dumclaw.config import DEFAULT_CONFIG, Config


@pytest.fixture
def temp_config_file():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".toml", delete=False) as f:
        yield Path(f.name)
    Path(f.name).unlink(missing_ok=True)


class TestConfigDefaults:
    """Tests for default configuration."""

    def test_default_config_values(self):
        assert DEFAULT_CONFIG["agent"]["name"] == "Dumclaw"
        assert DEFAULT_CONFIG["llm"]["provider"] == "ollama"
        assert DEFAULT_CONFIG["signing"]["mode"] == "bot_keys"

    def test_default_nsec_is_none(self):
        assert DEFAULT_CONFIG["agent"]["nsec"] is None

    def test_default_relays(self):
        assert DEFAULT_CONFIG["network"]["relay"] == "wss://relay.snort.social"


class TestConfigLoad:
    """Tests for config loading."""

    def test_load_creates_default(self, temp_config_file):
        config = Config.load(str(temp_config_file))
        assert config.data is not None

    def test_get_with_default(self, temp_config_file):
        config = Config.load(str(temp_config_file))
        result = config.get("nonexistent.key", "default_value")
        assert result == "default_value"

    def test_get_nested_value(self, temp_config_file):
        config = Config.load(str(temp_config_file))
        result = config.get("llm.model")
        assert result == "granite4:1b"


class TestConfigSet:
    """Tests for config setting."""

    def test_set_value(self, temp_config_file):
        config = Config.load(temp_config_file)
        config.set("agent.name", "TestBot")
        assert config.get("agent.name") == "TestBot"

    def test_set_nested_value(self, temp_config_file):
        config = Config.load(temp_config_file)
        config.set("custom.deep.value", "test")
        assert config.get("custom.deep.value") == "test"


class TestConfigSave:
    """Tests for config persistence."""

    def test_save_and_reload(self, temp_config_file):
        config = Config.load(temp_config_file)
        config.set("agent.name", "SavedBot")
        config.save()

        reloaded = Config.load(temp_config_file)
        assert reloaded.get("agent.name") == "SavedBot"
        Path(temp_config_file).unlink(missing_ok=True)
