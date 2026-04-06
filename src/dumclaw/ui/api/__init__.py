"""UI API routes."""

from dumclaw.ui.api.relay import router as relay_router
from dumclaw.ui.api.security import router as security_router
from dumclaw.ui.api.settings import router as settings_router

__all__ = ["relay_router", "security_router", "settings_router"]
