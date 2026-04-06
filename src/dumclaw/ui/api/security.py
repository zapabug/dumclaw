"""
Security & Npub Management API Routes
"""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from dumclaw.ui.state import get_web


class NpubRequest(BaseModel):
    npub: str


router = APIRouter(prefix="/security", tags=["security"])


@router.get("/npubs")
async def get_npubs() -> JSONResponse:
    """Get npub info for toggle."""
    from dumclaw.config import Config

    web = get_web()
    config = Config.load()
    return JSONResponse(
        {
            "dumclaw_npub": web._get_dumclaw_npub(),
            "owner_npub": config.get("security.owner_npub"),
            "allowed_npubs": config.get("security.allowed_npubs", []),
            "active": "dumclaw",
        }
    )


@router.post("/npub/toggle")
async def toggle_npub() -> JSONResponse:
    """Toggle between Dumclaw and owner npub."""
    web = get_web()
    web._npub_view = "owner" if getattr(web, "_npub_view", "dumclaw") == "dumclaw" else "dumclaw"
    return JSONResponse(
        {
            "active": web._npub_view,
            "npub": web._get_active_npub(),
        }
    )


@router.post("/add-npub")
async def add_npub(data: NpubRequest) -> JSONResponse:
    """Add an npub to allowed list (requires bunker permission in nip46 mode)."""
    npub = data.npub.strip()
    if not npub:
        return JSONResponse({"success": False, "error": "No npub provided"})

    web = get_web()
    approved, message = await web._request_bunker_permission("add_npub", npub)
    if not approved:
        return JSONResponse({"success": False, "error": f"Bunker denied: {message}"})

    from dumclaw.config import Config

    config = Config.load()
    allowed: list[str] = config.get("security.allowed_npubs", [])

    if npub not in allowed:
        allowed.append(npub)
        config.set("security.allowed_npubs", allowed)
        config.save()

    return JSONResponse({"success": True, "allowed_npubs": allowed})


@router.post("/remove-npub")
async def remove_npub(data: NpubRequest) -> JSONResponse:
    """Remove an npub from allowed list (requires bunker permission in nip46 mode)."""
    npub = data.npub.strip()

    web = get_web()
    approved, message = await web._request_bunker_permission("remove_npub", npub)
    if not approved:
        return JSONResponse({"success": False, "error": f"Bunker denied: {message}"})

    from dumclaw.config import Config

    config = Config.load()
    allowed: list[str] = config.get("security.allowed_npubs", [])

    if npub in allowed:
        allowed.remove(npub)
        config.set("security.allowed_npubs", allowed)
        config.save()

    return JSONResponse({"success": True, "allowed_npubs": allowed})
