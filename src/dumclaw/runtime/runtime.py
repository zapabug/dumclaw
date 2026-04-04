"""
Dumclaw Runtime Management

Manages runtime state, resource tracking, and lifecycle.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Any

import psutil


class RuntimeState(Enum):
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    PAUSED = "paused"
    ERROR = "error"


class ModelLoadState(Enum):
    UNLOADED = "unloaded"
    LOADING = "loading"
    LOADED = "loaded"
    ERROR = "error"


@dataclass
class RuntimeResources:
    """System resources at a point in time."""

    timestamp: float
    ram_used_mb: int
    ram_total_mb: int
    ram_percent: float
    disk_used_gb: float
    disk_total_gb: float
    cpu_percent: float
    vram_used_mb: int = 0
    vram_total_mb: int = 0


@dataclass
class ModelInfo:
    """Currently loaded model information."""

    name: str
    loaded_at: float = 0
    state: ModelLoadState = ModelLoadState.UNLOADED
    context_length: int = 0


@dataclass
class RuntimeStatus:
    """Current runtime status."""

    state: RuntimeState
    uptime_seconds: float
    model: ModelInfo | None
    resources: RuntimeResources | None
    conversation_count: int = 0
    total_requests: int = 0
    error_message: str = ""


class RuntimeManager:
    """Manages Dumclaw runtime state and resources."""

    def __init__(self) -> None:
        self._state = RuntimeState.STOPPED
        self._model: ModelInfo | None = None
        self._start_time: float = 0
        self._conversation_count: int = 0
        self._total_requests: int = 0
        self._error_message: str = ""
        self._observers: list[Callable[[RuntimeStatus], None]] = []
        self._resource_history: list[RuntimeResources] = []
        self._max_history: int = 60

    @property
    def state(self) -> RuntimeState:
        return self._state

    @property
    def uptime(self) -> float:
        if self._start_time == 0:
            return 0
        return time.time() - self._start_time

    def get_status(self) -> RuntimeStatus:
        return RuntimeStatus(
            state=self._state,
            uptime_seconds=self.uptime,
            model=self._model,
            resources=self._get_current_resources(),
            conversation_count=self._conversation_count,
            total_requests=self._total_requests,
            error_message=self._error_message,
        )

    def get_status_dict(self) -> dict[str, Any]:
        status = self.get_status()
        return {
            "state": status.state.value,
            "uptime_seconds": round(status.uptime_seconds, 1),
            "uptime_formatted": self._format_uptime(status.uptime_seconds),
            "model": {
                "name": status.model.name if status.model else None,
                "state": status.model.state.value if status.model else None,
            }
            if status.model
            else None,
            "resources": {
                "ram_used_mb": status.resources.ram_used_mb if status.resources else 0,
                "ram_total_mb": status.resources.ram_total_mb if status.resources else 0,
                "ram_percent": status.resources.ram_percent if status.resources else 0,
                "vram_used_mb": status.resources.vram_used_mb if status.resources else 0,
                "vram_total_mb": status.resources.vram_total_mb if status.resources else 0,
            }
            if status.resources
            else None,
            "conversation_count": status.conversation_count,
            "total_requests": status.total_requests,
            "error": status.error_message,
        }

    async def start(self) -> bool:
        """Start the runtime."""
        if self._state == RuntimeState.RUNNING:
            return True

        self._state = RuntimeState.STARTING
        self._start_time = time.time()
        self._notify_observers()

        try:
            await self._initialize()
            self._state = RuntimeState.RUNNING
            self._error_message = ""
            self._notify_observers()
            return True
        except Exception as e:
            self._state = RuntimeState.ERROR
            self._error_message = str(e)
            self._notify_observers()
            return False

    async def stop(self) -> bool:
        """Stop the runtime."""
        if self._state == RuntimeState.STOPPED:
            return True

        try:
            await self._cleanup()
            self._state = RuntimeState.STOPPED
            self._model = None
            self._start_time = 0
            self._notify_observers()
            return True
        except Exception as e:
            self._error_message = str(e)
            return False

    async def pause(self) -> bool:
        """Pause the runtime (keep state)."""
        if self._state != RuntimeState.RUNNING:
            return False
        self._state = RuntimeState.PAUSED
        self._notify_observers()
        return True

    async def resume(self) -> bool:
        """Resume from pause."""
        if self._state != RuntimeState.PAUSED:
            return False
        self._state = RuntimeState.RUNNING
        self._notify_observers()
        return True

    def load_model(self, name: str) -> bool:
        """Mark model as loaded."""
        self._model = ModelInfo(
            name=name,
            loaded_at=time.time(),
            state=ModelLoadState.LOADED,
        )
        self._notify_observers()
        return True

    def unload_model(self) -> bool:
        """Mark model as unloaded."""
        self._model = None
        self._notify_observers()
        return True

    def record_request(self) -> None:
        """Record a request (for metrics)."""
        self._total_requests += 1

    def record_conversation(self) -> None:
        """Record a new conversation."""
        self._conversation_count += 1

    def subscribe(self, callback: Callable[[RuntimeStatus], None]) -> None:
        """Subscribe to runtime state changes."""
        self._observers.append(callback)

    def unsubscribe(self, callback: Callable[[RuntimeStatus], None]) -> None:
        """Unsubscribe from runtime state changes."""
        self._observers.remove(callback)

    async def _initialize(self) -> None:
        """Initialize runtime resources."""
        pass

    async def _cleanup(self) -> None:
        """Cleanup runtime resources."""
        pass

    def _get_current_resources(self) -> RuntimeResources:
        """Get current system resources."""
        try:
            mem = psutil.virtual_memory()
            disk = psutil.disk_usage("/")
            cpu = psutil.cpu_percent(interval=0.1)

            resources = RuntimeResources(
                timestamp=time.time(),
                ram_used_mb=round(mem.used / (1024**2)),
                ram_total_mb=round(mem.total / (1024**2)),
                ram_percent=mem.percent,
                disk_used_gb=round(disk.used / (1024**3), 1),
                disk_total_gb=round(disk.total / (1024**3), 1),
                cpu_percent=cpu,
            )

            self._resource_history.append(resources)
            if len(self._resource_history) > self._max_history:
                self._resource_history.pop(0)

            return resources
        except Exception:
            return RuntimeResources(
                timestamp=time.time(),
                ram_used_mb=0,
                ram_total_mb=0,
                ram_percent=0,
                disk_used_gb=0,
                disk_total_gb=0,
                cpu_percent=0,
            )

    def _format_uptime(self, seconds: float) -> str:
        """Format uptime as human-readable string."""
        if seconds < 60:
            return f"{int(seconds)}s"
        if seconds < 3600:
            return f"{int(seconds // 60)}m {int(seconds % 60)}s"
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        return f"{hours}h {minutes}m"

    def _notify_observers(self) -> None:
        """Notify all observers of state change."""
        for callback in self._observers:
            try:
                callback(self.get_status())
            except Exception:
                pass


_runtime_manager: RuntimeManager | None = None


def get_runtime_manager() -> RuntimeManager:
    global _runtime_manager
    if _runtime_manager is None:
        _runtime_manager = RuntimeManager()
    return _runtime_manager


def reset_runtime_manager() -> None:
    global _runtime_manager
    _runtime_manager = None
