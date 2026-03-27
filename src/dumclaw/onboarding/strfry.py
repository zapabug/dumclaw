"""
Dumclaw v2 - Strfry Configuration Helper
Generate and manage strfry relay policies for advanced users
"""

import json
from dataclasses import dataclass, field
from typing import List, Optional
from pathlib import Path

@dataclass
class StrfryPolicy:
    """Strfry relay policy configuration."""
    
    whitelisted_pubkeys: List[str] = field(default_factory=list)
    allowed_kinds: List[int] = field(default_factory=lambda: [4, 14, 1059, 1])
    spam_keywords: List[str] = field(default_factory=list)
    rate_limit_per_minute: int = 10
    rate_limit_per_hour: int = 100
    gift_wrap_requires_p_tag: bool = True
    sync_from_relays: List[str] = field(default_factory=lambda: ["wss://relay.snort.social"])
    
    def to_json(self) -> str:
        """Export as JSON for strfry."""
        return json.dumps({
            "whitelistedPubkeys": self.whitelisted_pubkeys,
            "allowedKinds": self.allowed_kinds,
            "spamKeywords": self.spam_keywords,
            "rateLimit": {
                "perMinute": self.rate_limit_per_minute,
                "perHour": self.rate_limit_per_hour,
            },
            "giftWrapFilter": {
                "requiresPTag": self.gift_wrap_requires_p_tag,
            },
            "syncFromRelays": self.sync_from_relays,
        }, indent=2)
    
    def save(self, path: Path):
        """Save policy to file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'w') as f:
            f.write(self.to_json())
    
    @classmethod
    def from_json(cls, path: Path) -> "StrfryPolicy":
        """Load policy from file."""
        with open(path) as f:
            data = json.load(f)
        
        rate_limit = data.get("rateLimit", {})
        gift_wrap = data.get("giftWrapFilter", {})
        
        return cls(
            whitelisted_pubkeys=data.get("whitelistedPubkeys", []),
            allowed_kinds=data.get("allowedKinds", [4, 14, 1059, 1]),
            spam_keywords=data.get("spamKeywords", []),
            rate_limit_per_minute=rate_limit.get("perMinute", 10),
            rate_limit_per_hour=rate_limit.get("perHour", 100),
            gift_wrap_requires_p_tag=gift_wrap.get("requiresPTag", True),
            sync_from_relays=data.get("syncFromRelays", []),
        )


def generate_strfry_config(
    pubkeys: List[str],
    sync_relays: Optional[List[str]] = None,
    output_path: Optional[Path] = None
) -> StrfryPolicy:
    """Generate a strfry policy configuration.
    
    Args:
        pubkeys: List of whitelisted npubs
        sync_relays: List of relays to sync from
        output_path: Path to save the config (default: ~/.dumclaw/strfry-policy.json)
    """
    if output_path is None:
        output_path = Path.home() / ".dumclaw" / "strfry-policy.json"
    
    policy = StrfryPolicy(
        whitelisted_pubkeys=pubkeys,
        sync_from_relays=sync_relays or ["wss://relay.snort.social"],
    )
    
    policy.save(output_path)
    
    print(f"Strfry policy saved to: {output_path}")
    print(f"\nWhitelisted {len(pubkeys)} pubkeys:")
    for pubkey in pubkeys:
        print(f"  - {pubkey[:20]}...")
    
    return policy


def install_strfry_check() -> bool:
    """Check if strfry is installed."""
    import subprocess
    try:
        result = subprocess.run(
            ["strfry", "--version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.returncode == 0
    except (subprocess.SubprocessError, FileNotFoundError):
        return False


def get_strfry_instructions() -> str:
    """Return strfry installation instructions."""
    return """
Strfry Installation Instructions
================================

Strfry is a high-performance Nostr relay. For advanced users who want
relay-level filtering, install strfry:

1. Build from source:
   git clone https://github.com/hoytech/strfry.git
   cd strfry
   make
   sudo make install

2. Or use Docker:
   docker run -v ./strfry-data:/strfry-data \
     -p 7777:7777 \
     hoytech/strfry --live

3. Configure your policy file:
   dumclaw strfry generate-policy

4. Run strfry with your policy:
   strfry --policy /path/to/policy.json

See docs/why_strfry.md for detailed benefits.
"""


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "generate":
        # Generate example policy
        pubkeys = [
            "npub1example1...",
            "npub1example2...",
        ]
        generate_strfry_config(pubkeys)
    elif len(sys.argv) > 1 and sys.argv[1] == "check":
        if install_strfry_check():
            print("Strfry is installed.")
        else:
            print("Strfry is not installed.")
            print(get_strfry_instructions())
    else:
        print(get_strfry_instructions())
