"""
Dumclaw UI Models

Shared data classes used across the web UI.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum


class TierMode(Enum):
    DUM = "dum"
    AGENT = "agent"
    PRO = "pro"


TIER_COLORS: dict[TierMode, str] = {
    TierMode.DUM: "#2d5a27",
    TierMode.AGENT: "#cc5500",
    TierMode.PRO: "#8b0000",
}


class RelayStatus:
    def __init__(self, url: str):
        self.url = url
        self.connected = False
        self.last_check: datetime | None = None
        self.latency_ms: int | None = None


class CronJob:
    def __init__(self, name: str, schedule: str, skill: str):
        self.name = name
        self.schedule = schedule
        self.skill = skill
        self.enabled = True
        self.last_run: datetime | None = None
        self.next_run: datetime | None = None
        self.status = "idle"


class StartupItem:
    def __init__(self, name: str, status: str = "pending"):
        self.name = name
        self.status = status
