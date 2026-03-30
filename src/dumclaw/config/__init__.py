"""
Dumclaw v2 - TOML Configuration System
"""

import tomli
import tomli_w
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional, Dict, Any
import os

DEFAULT_CONFIG = {
    "agent": {
        "name": "Dumclaw",
        "npub": None,
        "nsec": None,
        "persona": "grumpy",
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

    config_path: Path = field(default=None)
    data: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def load(cls, config_path: Optional[str] = None) -> "Config":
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
        return config

    @classmethod
    def _get_default_path(cls) -> Path:
        """Get default config path."""
        xdg_config = os.environ.get("XDG_CONFIG_HOME")
        if xdg_config:
            base = Path(xdg_config)
        else:
            base = Path.home() / ".config"
        return base / "dumclaw" / "config.toml"

    def _expand_paths(self):
        """Expand ~ and environment variables in paths."""
        paths = self.data.get("paths", {})
        for key, value in paths.items():
            if isinstance(value, str):
                paths[key] = str(Path(value).expanduser().resolve())
        self.data["paths"] = paths

    def _merge_defaults(self):
        """Merge missing keys from DEFAULT_CONFIG into data."""

        def _deep_merge(base: dict, defaults: dict) -> dict:
            result = base.copy()
            for key, value in defaults.items():
                if key not in result:
                    result[key] = value
                elif isinstance(value, dict) and isinstance(result.get(key), dict):
                    result[key] = _deep_merge(result[key], value)
            return result

        self.data = _deep_merge(self.data, DEFAULT_CONFIG)

    def save(self, path: Optional[Path] = None):
        """Save configuration to file."""
        save_path = path or self.config_path
        if save_path:
            save_path.parent.mkdir(parents=True, exist_ok=True)
            # Convert None to empty string for TOML serialization
            serializable_data = self._remove_none(self.data)
            with open(save_path, "wb") as f:
                tomli_w.dump(serializable_data, f)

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
        value = self.data
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
        return value if value is not None else default

    def set(self, key: str, value: Any):
        """Set a config value using dot notation."""
        keys = key.split(".")
        data = self.data
        for k in keys[:-1]:
            if k not in data:
                data[k] = {}
            data = data[k]
        data[keys[-1]] = value

    def show(self):
        """Print configuration."""
        print(tomli_w.dumps(self.data))

    def is_initialized(self) -> bool:
        """Check if Dumclaw has been initialized."""
        return self.get("agent.npub") is not None

    def get_path(self, name: str) -> Path:
        """Get a configured path."""
        return Path(self.get(f"paths.{name}", f"~/.dumclaw/{name}"))

    def ensure_directories(self):
        """Create all configured directories."""
        for key in ["data_dir", "workspace_dir", "skills_dir"]:
            path = self.get_path(key.replace("_dir", ""))
            path.mkdir(parents=True, exist_ok=True)


def load_config(config_path: Optional[str] = None) -> Config:
    """Convenience function to load config."""
    return Config.load(config_path)
