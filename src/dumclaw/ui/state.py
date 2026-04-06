"""
UI State Manager

Shared state between web.py and API routers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dumclaw.ui.web import DumclawWeb


class UIState:
    """Singleton state manager for UI components."""

    _instance: UIState | None = None
    _web: DumclawWeb | None = None

    def __new__(cls) -> UIState:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def set_web(cls, web: DumclawWeb) -> None:
        cls._web = web

    @classmethod
    def get_web(cls) -> DumclawWeb | None:
        return cls._web


def get_web() -> DumclawWeb:
    """Get the current web instance."""
    from fastapi import HTTPException

    web = UIState.get_web()
    if web is None:
        raise HTTPException(status_code=500, detail="Web server not initialized")
    return web
