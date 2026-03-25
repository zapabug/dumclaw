"""
Dumclaw v2 - Config defaults
"""

from pathlib import Path
import os

# Get base directory
BASE_DIR = Path(__file__).parent.parent.parent.parent

# Default paths
DEFAULT_DATA_DIR = Path.home() / ".dumclaw" / "data"
DEFAULT_WORKSPACE_DIR = Path.home() / ".dumclaw" / "workspace"
DEFAULT_SKILLS_DIR = Path.home() / ".dumclaw" / "skills"

# Database files
MEMORY_DB = "memory.db"
WORKAROUNDS_DB = "workarounds.db"
DUMCLAW_DB = "dumclaw.db"

# Default relays
DEFAULT_RELAY = "wss://relay.snort.social"
STRFRY_DEFAULT_URL = "ws://127.0.0.1:7777"

# Model tiers
TIER_MINIMAL = "minimal"      # 500M-1B (direct execute)
TIER_AGENT = "agent"          # 9B-20B (semi-auto)
TIER_PRO = "pro"             # Any + cloud

# Ollama defaults
OLLAMA_URL = "http://localhost:11434"
DEFAULT_MODEL = "granite4:1b"
DEFAULT_EMBEDDING_MODEL = "nomic-embed-text"

# Persona types
PERSONA_GRUMPY = "grumpy"
PERSONA_FRIENDLY = "friendly"
PERSONA_CUSTOM = "custom"

# Network modes
MODE_NOSTR_ONLY = "nostr_only"
MODE_NOSTR_WEB = "nostr_web"
MODE_WEB_ONLY = "web_only"
