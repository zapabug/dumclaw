"""
Dumclaw v2 - Privacy Shield
Ensures user identity is never exposed to the network
"""

import re
import hashlib
from dataclasses import dataclass
from typing import List, Optional, Set
from datetime import datetime

from dumclaw.config import Config

@dataclass
class PrivacyViolation:
    """Records a potential privacy violation."""
    timestamp: str
    source: str
    violation_type: str
    details: str
    blocked: bool

class PrivacyShield:
    """
    Privacy shield that ensures user identity never leaves the device.
    
    Core principle: Only Dumclaw's npub is shared. User's npub, contacts,
    and behavioral patterns stay local.
    """
    
    # Patterns that might leak user identity
    # Nostr bech32 keys: npub1/nsec1 followed by bech32 chars (minimum 30 chars)
    # Bech32 charset: qpzry9x8gf2tvdw0s3jn54khce6mua7l
    LEAK_PATTERNS = [
        r'npub1[qpzry9x8gf2tvdw0s3jn54khce6mua7l]{30,}',  # User npubs
        r'nsec1[qpzry9x8gf2tvdw0s3jn54khce6mua7l]{30,}',  # Private keys
        r'private[a-z_]*key',   # Key references
        r'user[a-z_]*npub',   # User pubkey variable names
        r'my[a-z_]*key',       # Personal key references
    ]
    
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config.load()
        self.enabled = self.config.get("privacy.shield_enabled", True)
        self.violations: List[PrivacyViolation] = []
        self.audit_log: List[str] = []
    
    def log(self, message: str):
        """Log an audit message."""
        timestamp = datetime.now().isoformat()
        entry = f"[{timestamp}] {message}"
        self.audit_log.append(entry)
    
    def check_output(self, content: str, source: str = "unknown") -> str:
        """
        Check output for privacy violations and sanitize.
        
        Returns sanitized content with violations logged.
        """
        if not self.enabled:
            return content
        
        violations_found = []
        
        for pattern in self.LEAK_PATTERNS:
            matches = re.findall(pattern, content, re.IGNORECASE)
            if matches:
                for match in matches:
                    violations_found.append(match)
                    self._record_violation(
                        source=source,
                        violation_type="identity_pattern",
                        details=f"Potential user identity: {match[:20]}..."
                    )
        
        # Redact found violations
        sanitized = content
        for violation in violations_found:
            sanitized = sanitized.replace(
                violation,
                f"[REDACTED:{len(violation)}chars]"
            )
        
        if violations_found:
            self.log(f"BLOCKED {len(violations_found)} privacy leaks from {source}")
        
        return sanitized
    
    def check_npub(self, npub: str, context: str = "") -> bool:
        """
        Check if an npub might be a user npub that should be blocked.
        
        Returns True if the npub appears safe (likely Dumclaw's npub).
        Returns False if it appears to be a user npub that should be isolated.
        """
        dumclaw_npub = self.config.get("agent.npub")
        
        # If we have Dumclaw's npub, check if this is different
        if dumclaw_npub and npub != dumclaw_npub:
            self._record_violation(
                source="npub_check",
                violation_type="user_npub_detected",
                details=f"User npub detected in context: {context[:50]}..."
            )
            return False
        
        return True
    
    def isolate_user_content(self, content: str) -> str:
        """
        Process user content before it leaves the device.
        
        This strips behavioral patterns and rephrases for API calls.
        """
        # TODO: Implement behavioral stripping
        # - Remove typos
        # - Normalize language
        # - Compress to minimal tokens
        # - Strip timing information
        
        return content
    
    def _record_violation(
        self,
        source: str,
        violation_type: str,
        details: str
    ):
        """Record a privacy violation."""
        violation = PrivacyViolation(
            timestamp=datetime.now().isoformat(),
            source=source,
            violation_type=violation_type,
            details=details,
            blocked=True
        )
        self.violations.append(violation)
        self.log(f"VIOLATION: {violation_type} in {source} - {details}")
    
    def get_violations(self) -> List[PrivacyViolation]:
        """Get all recorded violations."""
        return self.violations.copy()
    
    def get_audit_log(self) -> List[str]:
        """Get the full audit log."""
        return self.audit_log.copy()
    
    def export_audit(self, path: str):
        """Export audit log to file."""
        with open(path, 'w') as f:
            f.write("\n".join(self.audit_log))
    
    def should_share_npub(self, context: str) -> bool:
        """
        Determine if Dumclaw's npub should be shared in this context.
        
        Safe to share:
        - Skill announcements (NIP-89)
        - ContextVM queries
        - Public notes (kind:1)
        - DMs to other Dumclaw agents
        
        Should be careful:
        - External API calls (use anonymized)
        """
        safe_contexts = {
            "nostr_event",
            "skill_announcement",
            "contextvm_query",
            "public_note",
            "dm_to_agent"
        }
        
        return context in safe_contexts


class OutputSanitizer:
    """Sanitize output before sending to network."""
    
    def __init__(self, privacy_shield: Optional[PrivacyShield] = None):
        self.shield = privacy_shield or PrivacyShield()
    
    def sanitize_response(self, response: str, context: str = "response") -> str:
        """Sanitize a response before sending."""
        # Check for privacy violations
        response = self.shield.check_output(response, source=context)
        
        # Remove any remaining npub/nsec references
        response = self._redact_nostr_keys(response)
        
        # Remove potentially identifying information
        response = self._redact_identifiers(response)
        
        return response
    
    def _redact_nostr_keys(self, content: str) -> str:
        """Redact Nostr keys from content."""
        # Bech32 charset per BIP 173: qpzry9x8gf2tvdw0s3jn54khce6mua7l
        bech32_chars = 'qpzry9x8gf2tvdw0s3jn54khce6mua7l'
        patterns = [
            (f'npub1[{bech32_chars}]{{30,}}', '[npub]'),
            (f'nsec1[{bech32_chars}]{{30,}}', '[PRIVATE_KEY_REDACTED]'),
            (r'0x[a-fA-F0-9]{64}', '[hex_key]'),
        ]
        
        result = content
        for pattern, replacement in patterns:
            result = re.sub(pattern, replacement, result)
        
        return result
    
    def _redact_identifiers(self, content: str) -> str:
        """Redact potentially identifying information."""
        patterns = [
            (r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[email]'),
            (r'\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b', '[phone]'),
            (r'\b\d{3}-\d{2}-\d{4}\b', '[ssn]'),
        ]
        
        result = content
        for pattern, replacement in patterns:
            result = re.sub(pattern, replacement, result)
        
        return result


# Global instance
_global_shield: Optional[PrivacyShield] = None

def get_shield() -> PrivacyShield:
    """Get or create the global privacy shield."""
    global _global_shield
    if _global_shield is None:
        _global_shield = PrivacyShield()
    return _global_shield


if __name__ == "__main__":
    shield = PrivacyShield()
    
    # Test violation detection
    test_content = "My npub is npub1abc123... and I want to share it"
    sanitized = shield.check_output(test_content, "test")
    
    print(f"Original: {test_content}")
    print(f"Sanitized: {sanitized}")
    print(f"Violations: {len(shield.get_violations())}")
