"""
Settings API Routes

Cloud, filters, and privacy settings.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel


class CloudSettingsRequest(BaseModel):
    enabled: bool | None = None
    provider: str | None = None
    endpoint: str | None = None
    api_key: str | None = None
    show_ollama_cloud: bool | None = None


class FiltersSettingsRequest(BaseModel):
    kind_1: bool | None = None
    kind_4: bool | None = None
    kind_1059: bool | None = None
    kinds: list[int] | None = None


class PrivacySettingsRequest(BaseModel):
    shield_enabled: bool | None = None
    cloud_escalation: bool | None = None


router = APIRouter(tags=["settings"])


@router.get("/cloud/settings")
async def get_cloud_settings() -> JSONResponse:
    """Get cloud settings."""
    from dumclaw.config import Config

    config = Config.load()
    return JSONResponse(
        {
            "enabled": config.get("cloud.enabled", False),
            "provider": config.get("cloud.provider", "routstr"),
            "endpoint": config.get("cloud.endpoint", ""),
            "api_key_set": bool(config.get("cloud.api_key")),
            "show_ollama_cloud": config.get("cloud.show_ollama_cloud", False),
        }
    )


@router.post("/cloud/settings")
async def save_cloud_settings(data: CloudSettingsRequest) -> dict[str, Any]:
    """Save cloud settings."""
    from dumclaw.config import Config

    config = Config.load()

    if data.enabled is not None:
        config.set("cloud.enabled", bool(data.enabled))
    if data.provider is not None:
        config.set("cloud.provider", data.provider)
    if data.endpoint is not None:
        config.set("cloud.endpoint", data.endpoint)
    if data.api_key is not None:
        config.set("cloud.api_key", data.api_key)
    if data.show_ollama_cloud is not None:
        config.set("cloud.show_ollama_cloud", bool(data.show_ollama_cloud))

    config.save()
    return {"success": True}


@router.get("/cloud/test")
async def test_cloud_connection() -> dict[str, Any]:
    """Test cloud endpoint connection."""
    from dumclaw.config import Config

    config = Config.load()

    endpoint = config.get("cloud.endpoint", "")
    api_key = config.get("cloud.api_key", "")

    if not endpoint or not api_key:
        return {"success": False, "error": "Endpoint and API key required"}

    try:
        import requests

        headers = {"Authorization": f"Bearer {api_key}"}
        response = requests.get(f"{endpoint.rstrip('/')}/models", headers=headers, timeout=10)
        if response.status_code == 200:
            return {"success": True, "models": response.json().get("data", [])}
        else:
            return {"success": False, "error": f"Status {response.status_code}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.get("/filters/settings")
async def get_filters_settings() -> JSONResponse:
    """Get filters settings."""
    from dumclaw.config import Config

    config = Config.load()
    return JSONResponse(
        {
            "kind_1": config.get("filters.kind_1", True),
            "kind_4": config.get("filters.kind_4", True),
            "kind_1059": config.get("filters.kind_1059", True),
            "kinds": config.get("filters.kinds", [1, 4, 1059]),
        }
    )


@router.post("/filters/settings")
async def save_filters_settings(data: FiltersSettingsRequest) -> dict[str, Any]:
    """Save filters settings."""
    from dumclaw.config import Config

    config = Config.load()

    if data.kind_1 is not None:
        config.set("filters.kind_1", bool(data.kind_1))
    if data.kind_4 is not None:
        config.set("filters.kind_4", bool(data.kind_4))
    if data.kind_1059 is not None:
        config.set("filters.kind_1059", bool(data.kind_1059))
    if data.kinds is not None:
        config.set("filters.kinds", data.kinds)

    config.save()
    return {"success": True}


@router.get("/privacy/settings")
async def get_privacy_settings() -> JSONResponse:
    """Get privacy settings."""
    from dumclaw.config import Config

    config = Config.load()
    return JSONResponse(
        {
            "shield_enabled": config.get("privacy.shield_enabled", True),
            "cloud_escalation": config.get("privacy.cloud_escalation", False),
        }
    )


@router.post("/privacy/settings")
async def save_privacy_settings(data: PrivacySettingsRequest) -> dict[str, Any]:
    """Save privacy settings."""
    from dumclaw.config import Config

    config = Config.load()

    if data.shield_enabled is not None:
        config.set("privacy.shield_enabled", bool(data.shield_enabled))
    if data.cloud_escalation is not None:
        config.set("privacy.cloud_escalation", bool(data.cloud_escalation))

    config.save()
    return {"success": True}
