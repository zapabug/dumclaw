"""
Dumclaw Session Management

Manages on-demand model loading/unloading for resource efficiency.
"""

import asyncio
import time
from enum import Enum
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ..config import Config


class SessionState(Enum):
    IDLE = "idle"
    WARMING = "warming"
    ACTIVE = "active"
    COOLING = "cooling"


class SessionManager:
    def __init__(self, config: "Config") -> None:
        self.config = config
        self.state = SessionState.IDLE
        self._idle_timer: asyncio.TimerHandle | None = None
        self._last_activity: float = 0

    @property
    def mode(self) -> str:
        return str(self.config.get("session.mode", "on_demand"))

    @property
    def idle_timeout(self) -> int:
        return int(self.config.get("session.idle_timeout_seconds", 300))

    @property
    def keep_warm(self) -> int:
        return int(self.config.get("session.keep_warm_seconds", 60))

    async def start_session(self) -> bool:
        if self.state == SessionState.ACTIVE:
            await self.ping()
            return True

        if self.state == SessionState.WARMING:
            return False

        self.state = SessionState.WARMING
        self._notify_observers()

        await asyncio.sleep(0.5)

        self.state = SessionState.ACTIVE
        self._last_activity = time.time()
        self._notify_observers()

        if self.mode == "on_demand":
            self._start_idle_timer()

        return True

    async def end_session(self) -> bool:
        if self.state == SessionState.IDLE:
            return True

        if self.state == SessionState.COOLING:
            return False

        self._cancel_idle_timer()

        self.state = SessionState.COOLING
        self._notify_observers()

        await asyncio.sleep(0.5)

        self.state = SessionState.IDLE
        self._notify_observers()

        return True

    async def ping(self) -> None:
        self._last_activity = time.time()
        if self.mode == "on_demand":
            self._start_idle_timer()

    def get_state(self) -> SessionState:
        return self.state

    def get_state_value(self) -> str:
        return self.state.value

    def get_websocket_update(self) -> dict[str, Any]:
        return {
            "action": "session_state",
            "state": self.state.value,
        }

    def _start_idle_timer(self) -> None:
        self._cancel_idle_timer()
        if self.mode == "always_on":
            return

        loop = asyncio.get_event_loop()
        self._idle_timer = loop.call_later(
            self.idle_timeout,
            lambda: asyncio.create_task(self.end_session()),
        )

    def _cancel_idle_timer(self) -> None:
        if self._idle_timer:
            self._idle_timer.cancel()
            self._idle_timer = None

    def _notify_observers(self) -> None:
        pass


_session_manager: "SessionManager | None" = None


def get_session_manager(config: "Config | None" = None) -> SessionManager:
    global _session_manager
    if _session_manager is None:
        if config is None:
            from ..config import Config

            config = Config.load()
        _session_manager = SessionManager(config)
    return _session_manager


def reset_session_manager() -> None:
    global _session_manager
    _session_manager = None
