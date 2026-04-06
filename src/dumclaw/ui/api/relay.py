"""
Relay Management API Routes
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from dumclaw.ui.state import get_web


class AddRelayRequest(BaseModel):
    url: str


router = APIRouter(prefix="/relays", tags=["relays"])


@router.get("")
async def get_relays() -> list[dict[str, Any]]:
    """Get relay list with status."""
    web = get_web()
    return web._get_relays_json()


@router.post("")
async def add_relay(data: AddRelayRequest) -> JSONResponse:
    """Add a relay with connection test."""
    from dumclaw.config import Config

    url = data.url.strip()
    if not url:
        return JSONResponse({"success": False, "error": "No URL provided"})

    if not url.startswith("wss://") and not url.startswith("ws://"):
        url = "wss://" + url

    web = get_web()
    try:
        result = await web._test_relay_connection(url)
        if result["success"]:
            config = Config.load()
            relays: list[str] = config.get("network.relays", [])
            if isinstance(relays, str):
                import json

                relays = json.loads(relays)
            if not isinstance(relays, list):
                relays = []
            if url not in relays:
                relays.append(url)
            config.set("network.relays", relays)
            config.save()
            return JSONResponse({"success": True, "relays": relays})
        else:
            return JSONResponse(
                {"success": False, "error": result.get("error", "Connection failed")}
            )
    except Exception as e:
        return JSONResponse({"success": False, "error": str(e)})


@router.delete("/{url:path}")
async def remove_relay(url: str) -> JSONResponse:
    """Remove a relay."""
    from dumclaw.config import Config

    if not url:
        return JSONResponse({"success": False, "error": "No URL provided"})

    config = Config.load()
    relays: list[str] = config.get("network.relays", [])
    if isinstance(relays, str):
        import json

        relays = json.loads(relays)
    if isinstance(relays, list) and url in relays:
        relays.remove(url)
        config.set("network.relays", relays)
        config.save()

    return JSONResponse({"success": True, "relays": relays})
