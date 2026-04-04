"""
Dumclaw v2 - TOML Configuration System
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import tomli
import tomli_w

# Data directory for Dumclaw
DUMCLAW_DATA_DIR = Path.home() / ".dumclaw"
CLIENT_KEYS_FILE = DUMCLAW_DATA_DIR / "client_keys.json"

DEFAULT_CONFIG = {
    "agent": {
        "name": "Dumclaw",
        "npub": None,
        "nsec": None,
        "persona": "grumpy",
    },
    "runtime": {
        "mode": "cli",  # "cli" | "nostr" | "web"
    },
    "signing": {
        "mode": "bot_keys",  # "bot_keys" or "nip46"
        "nip46_uri": None,  # NIP-46 connection URI (for nip46 mode)
    },
    "network": {
        "mode": "nostr_web",
        "relay": "wss://relay.snort.social",
        "strfry": {
            "enabled": False,
            "url": "ws://127.0.0.1:7777",
            "sync_from": ["wss://relay.snort.social"],
        },
    },
    "llm": {
        "provider": "ollama",
        "model": "granite4:1b",
        "embedding_model": "nomic-embed-text",
        "tier": "dumclaw",
        "ollama_url": "http://localhost:11434",
        "model_dum": "qwen2:1.5b",
        "model_agent": "deepseek-coder-v2:16b",
        "model_pro": "deepseek-coder-v2:16b",
    },
    "cloud": {
        "enabled": False,
        "provider": "routstr",
        "endpoint": "https://api.routstr.io",
        "api_key": None,
        "show_ollama_cloud": False,
    },
    "privacy": {
        "shield_enabled": True,
        "cloud_escalation": False,
    },
    "security": {
        "owner_npub": None,
        "admin_npub": None,
        "allowed_npubs": [],
    },
    "memory": {
        "enabled": True,
        "embed_on_idle": True,
        "idle_threshold_minutes": 5,
        "schedule_mode": "auto",
    },
    "web": {
        "host": "0.0.0.0",
        "port": 8080,
        "enabled": True,
    },
    "session": {
        "mode": "on_demand",  # "always_on" | "on_demand"
        "idle_timeout_seconds": 300,  # 5 min default
        "keep_warm_seconds": 60,  # Grace period before full unload
    },
    "paths": {
        "data_dir": "~/.dumclaw/data",
        "workspace_dir": "~/.dumclaw/workspace",
        "skills_dir": "~/.dumclaw/skills",
    },
}


@dataclass
class Config:
    """
    Dumclaw configuration manager.
    Loads and saves TOML config files.
    """

    config_path: Path | None = field(default=None)
    data: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def load(cls, config_path: str | None = None) -> "Config":
        """Load configuration from file or create default."""
        if config_path:
            path = Path(config_path)
        else:
            path = cls._get_default_path()

        config = cls(config_path=path)

        if path.exists():
            try:
                with open(path, "rb") as f:
                    config.data = tomli.load(f)
                # Merge defaults for missing keys
                config._merge_defaults()
            except Exception as e:
                print(f"Error loading config: {e}")
                config.data = DEFAULT_CONFIG.copy()
        else:
            config.data = DEFAULT_CONFIG.copy()

        config._expand_paths()
        config.ensure_keys()
        return config

    @classmethod
    def _get_default_path(cls) -> Path:
        """Get default config path."""
        classic_path = Path.home() / ".config" / "dumclaw" / "config.toml"
        xdg_path = (
            Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
            / "dumclaw"
            / "config.toml"
        )

        # Prefer location with existing config
        if classic_path.exists():
            return classic_path
        if xdg_path.exists():
            return xdg_path

        # No config exists - prefer classic location
        return classic_path

    def _expand_paths(self) -> None:
        """Expand ~ and environment variables in paths."""
        paths = self.data.get("paths", {})
        for key, value in paths.items():
            if isinstance(value, str):
                paths[key] = str(Path(value).expanduser().resolve())
        self.data["paths"] = paths

    def _merge_defaults(self) -> None:
        """Merge missing keys from DEFAULT_CONFIG into data."""

        def _deep_merge(base: dict[str, Any], defaults: dict[str, Any]) -> dict[str, Any]:
            result = base.copy()
            for key, value in defaults.items():
                if key not in result:
                    result[key] = value
                elif isinstance(value, dict) and isinstance(result.get(key), dict):
                    result[key] = _deep_merge(result[key], value)
            return result

        self.data = _deep_merge(self.data, DEFAULT_CONFIG)
        self._extract_bunker_pubkey()

    def _extract_bunker_pubkey(self) -> None:
        """Extract bunker_pubkey and secret from nip46_uri for nip46 signing mode."""
        if self.get("signing.mode") == "nip46":
            nip46_uri = self.get("signing.nip46_uri")
            if nip46_uri:
                from ..network.nip46_client import parse_bunker_uri

                parsed = parse_bunker_uri(nip46_uri)
                if parsed and parsed.get("pubkey"):
                    needs_save = False

                    if not self.get("signing.bunker_pubkey"):
                        self.set("signing.bunker_pubkey", parsed["pubkey"])
                        needs_save = True

                    if not self.get("signing.bunker_secret") and parsed.get("secret"):
                        self.set("signing.bunker_secret", parsed["secret"])
                        needs_save = True

                    if not self.get("signing.nip46_relays") and parsed.get("relays"):
                        self.set("signing.nip46_relays", parsed["relays"])
                        self.set("signing.relays", json.dumps(parsed["relays"]))
                        needs_save = True

                    if needs_save:
                        self.save()

    def save(self, path: Path | None = None) -> None:
        """Save configuration to file atomically (temp file + rename)."""
        import os

        save_path = path or self.config_path
        if save_path:
            save_path.parent.mkdir(parents=True, exist_ok=True)
            serializable_data = self._remove_none(self.data)

            temp_fd, temp_path_str = tempfile.mkstemp(suffix=".toml", dir=save_path.parent)
            temp_path = Path(temp_path_str)

            try:
                with os.fdopen(temp_fd, "wb") as f:
                    tomli_w.dump(serializable_data, f)

                os.replace(temp_path, save_path)
            except Exception:
                if temp_path.exists():
                    temp_path.unlink()
                raise

    def _remove_none(self, obj: Any) -> Any:
        """Recursively remove None values from dict/list for TOML serialization."""
        if isinstance(obj, dict):
            return {k: self._remove_none(v) for k, v in obj.items() if v is not None}
        elif isinstance(obj, list):
            return [self._remove_none(item) for item in obj if item is not None]
        return obj

    def get(self, key: str, default: Any = None) -> Any:
        """Get a config value using dot notation (e.g. 'llm.model')."""
        keys = key.split(".")
        value: Any = self.data
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
        return value if value is not None else default

    def set(self, key: str, value: Any) -> None:
        """Set a config value using dot notation."""
        keys = key.split(".")
        data = self.data
        for k in keys[:-1]:
            if k not in data:
                data[k] = {}
            data = data[k]
        data[keys[-1]] = value

    def show(self) -> None:
        """Print configuration."""
        print(tomli_w.dumps(self.data))

    def is_initialized(self) -> bool:
        """Check if Dumclaw has been initialized."""
        return self.get("agent.npub") is not None

    def get_path(self, name: str) -> Path:
        """Get a configured path."""
        return Path(self.get(f"paths.{name}", f"~/.dumclaw/{name}"))

    def ensure_directories(self) -> None:
        """Create all configured directories."""
        for key in ["data_dir", "workspace_dir", "skills_dir"]:
            path = self.get_path(key.replace("_dir", ""))
            path.mkdir(parents=True, exist_ok=True)

    def ensure_keys(self, force_regenerate: bool = False) -> None:
        """
        Ensure Dumclaw client keys exist at startup.

        Creates ~/.dumclaw/client_keys.json with a new keypair if it doesn't exist.
        Also saves the key to config as signing.client_nsec for easy access.

        Args:
            force_regenerate: If True, always generate new keys (for QR setup flow)
        """
        global CLIENT_KEYS_FILE, DUMCLAW_DATA_DIR

        DUMCLAW_DATA_DIR.mkdir(parents=True, exist_ok=True)

        if not force_regenerate and CLIENT_KEYS_FILE.exists():
            try:
                with open(CLIENT_KEYS_FILE) as f:
                    keys_data = json.load(f)
                if keys_data.get("client_nsec"):
                    self.set("signing.client_nsec", keys_data["client_nsec"])
                    return
            except Exception:
                pass

        try:
            from nostr_sdk import Keys

            keys = Keys.generate()
            nsec = keys.secret_key().to_hex()
            npub = keys.public_key().to_hex()

            keys_data = {
                "client_nsec": nsec,
                "client_npub": npub,
            }

            with open(CLIENT_KEYS_FILE, "w") as f:
                json.dump(keys_data, f, indent=2)

            self.set("signing.client_nsec", nsec)
        except ImportError:
            pass


def load_config(config_path: str | None = None) -> Config:
    """Convenience function to load config."""
    return Config.load(config_path)


def is_cli_mode(config: Config | None = None) -> bool:
    """Check if Dumclaw is running in CLI mode (Nostr features disabled)."""
    if config is None:
        config = Config.load()
    return str(config.get("runtime.mode", "cli")) == "cli"


def is_nostr_mode(config: Config | None = None) -> bool:
    """Check if Dumclaw is running in Nostr mode (full Nostr features)."""
    if config is None:
        config = Config.load()
    return str(config.get("runtime.mode", "cli")) == "nostr"
