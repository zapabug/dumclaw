"""
Secret Scanner for Dumclaw.

Scans outbound tool arguments for sensitive data.
Based on DELTA's executor.py secret scanning pattern.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

OUTBOUND_SKILLS = frozenset(
    {
        "send_dm",
        "post_note",
        "reply_dm",
        "add_allowed_npub",
        "set_admin_npub",
    }
)

SAFE_ARGS = {"recipient", "pubkey", "author", "contact"}

SECRET_PATTERNS = [
    re.compile(r"nsec1[qpzry9x8gf2tvdw0s3jn54khce6mua7l]{58}"),
    re.compile(r"0x[0-9a-f]{64}", re.IGNORECASE),
    re.compile(r"(?:sk|api[_-]?key|secret[_-]?key)[\s]*[=:][\s]*[\"'][^\"']{10,}"),
    re.compile(r"-----BEGIN\s+(?:RSA\s+)?PRIVATE\s+KEY-----"),
    re.compile(r"-----BEGIN\s+EC\s+PRIVATE\s+KEY-----"),
]


@dataclass
class SecretScanResult:
    """Result of secret scan."""

    clean: bool
    message: str = ""
    field: str = ""


def scan_for_secrets(skill_name: str, args: dict[str, Any]) -> SecretScanResult:
    """Scan tool arguments for sensitive data.

    Args:
        skill_name: Name of skill being called
        args: Arguments being passed to skill

    Returns:
        SecretScanResult with clean=True if no secrets found
    """
    if skill_name not in OUTBOUND_SKILLS:
        return SecretScanResult(clean=True)

    for key, value in args.items():
        if not isinstance(value, str) or len(value) < 10:
            continue

        if key in SAFE_ARGS:
            if re.search(r"nsec1[qpzry9x8gf2tvdw0s3jn54khce6mua7l]{58}", value, re.IGNORECASE):
                return SecretScanResult(
                    clean=False,
                    message=f"Blocked: nsec private key detected in '{key}'",
                    field=key,
                )
            continue

        for pattern in SECRET_PATTERNS:
            if pattern.search(value):
                return SecretScanResult(
                    clean=False,
                    message=f"Blocked: potential secret detected in '{key}'",
                    field=key,
                )

    return SecretScanResult(clean=True)
