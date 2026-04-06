"""
Setup API Routes

First-run setup wizard endpoints.
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel

router = APIRouter(prefix="/setup", tags=["setup"])

DEFAULT_RELAYS = [
    "wss://relay.nip46.com",
    "wss://relay.primal.net",
    "wss://relay.snort.social",
]


def is_initialized() -> bool:
    """Check if Dumclaw has been initialized."""
    from dumclaw.config import Config

    config = Config.load()
    return config.is_initialized()


class CompleteSetupRequest(BaseModel):
    name: str = "Dumclaw"
    persona: str = "professional"
    bunker_uri: str | None = None
    bunker_secret: str | None = None
    relays: list[str] = DEFAULT_RELAYS
    ollama_url: str = "http://localhost:11434"
    primary_model: str = ""
    nsec: str | None = None


@router.get("/status")
async def get_setup_status() -> dict[str, Any]:
    """Check if setup is needed."""
    return {"needs_setup": not is_initialized()}


@router.get("/qr")
async def get_setup_qr() -> JSONResponse:
    """Generate QR code data for bunker setup."""
    from dumclaw.setup.flow import SetupFlow

    setup = SetupFlow()
    qr_data = setup.generate_qr_data()

    return JSONResponse(
        {
            "uri": qr_data["uri"],
            "client_pubkey": qr_data["client_pubkey"],
            "relays": qr_data["relays"],
        }
    )


@router.get("/qr.png", response_model=None)
async def get_setup_qr_image() -> Response:
    """Get QR code as PNG image."""
    from dumclaw.setup.flow import SetupFlow

    setup = SetupFlow()
    qr_data = setup.generate_qr_data()

    try:
        import io

        import qrcode

        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(qr_data["uri"])
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")

        buf = io.BytesIO()
        img.save(buf)
        buf.seek(0)

        return Response(content=buf.read(), media_type="image/png")

    except ImportError:
        return JSONResponse(content={"error": "qrcode library not installed"}, status_code=500)


@router.post("/wait")
async def wait_for_bunker() -> JSONResponse:
    """Wait for bunker connection (long-poll)."""
    from dumclaw.setup.flow import SetupFlow

    setup = SetupFlow()
    setup._load_state()

    if not setup.state or not setup.keys:
        return JSONResponse({"success": False, "error": "No setup in progress"})

    try:
        bunker_pk = await setup.wait_for_connection(timeout=60)
        return JSONResponse({"success": True, "bunker_pubkey": bunker_pk, "status": "connected"})
    except TimeoutError:
        return JSONResponse({"success": False, "error": "Timeout"})
    except Exception as e:
        return JSONResponse({"success": False, "error": str(e)})


@router.post("/generate-keys")
async def generate_keys() -> dict[str, str]:
    """Generate a new Nostr keypair."""
    try:
        from nostr_sdk import Keys

        keys = Keys.generate()
        nsec_hex = keys.secret_key().to_hex()
        pubkey_hex = keys.public_key().to_hex()

        from bech32 import bech32_encode, convertbits

        priv_bytes = bytes.fromhex(nsec_hex)
        priv_bits = convertbits(list(priv_bytes), 8, 5)
        if priv_bits is None:
            return {"error": "Failed to encode private key"}
        nsec = bech32_encode("nsec", priv_bits)

        pub_bytes = bytes.fromhex(pubkey_hex)
        pub_bits = convertbits(list(pub_bytes), 8, 5)
        if pub_bits is None:
            return {"error": "Failed to encode public key"}
        npub = bech32_encode("npub", pub_bits)

        return {
            "pubkey_hex": pubkey_hex,
            "nsec": nsec,
            "npub": npub,
        }
    except Exception as e:
        return {"error": str(e)}


@router.get("/detect-ollama")
async def detect_ollama(url: str = "http://localhost:11434") -> dict[str, Any]:
    """Detect Ollama and list available models."""
    from dumclaw.llm.ollama import OllamaClient

    try:
        client = OllamaClient(ollama_url=url)
        models = client.list_local_models()
        return {
            "available": True,
            "url": url,
            "models": models,
        }
    except Exception:
        return {
            "available": False,
            "url": url,
            "models": [],
        }


@router.post("/complete")
async def complete_setup(data: CompleteSetupRequest) -> JSONResponse:
    """Complete the setup and save configuration."""
    from dumclaw.config import Config

    try:
        config = Config.load()

        config.set("agent.name", data.name)
        config.set("agent.persona", data.persona)

        if data.bunker_uri:
            from dumclaw.nip46 import parse_uri

            parsed = parse_uri(data.bunker_uri)
            if parsed:
                config.set("signing.mode", "nip46")
                config.set("signing.bunker_pubkey", parsed.get("pubkey", ""))
                if parsed.get("secret"):
                    config.set("signing.bunker_secret", parsed["secret"])
                config.set(
                    "signing.relays",
                    json.dumps(parsed.get("relays", DEFAULT_RELAYS)),
                )
        elif data.nsec:
            config.set("signing.mode", "bot_keys")
            config.set("agent.nsec", data.nsec)
            from nostr_sdk import Keys

            keys = Keys.parse(data.nsec)
            config.set("agent.npub", keys.public_key().to_hex())

        config.set("llm.model", data.primary_model or "granite4:1b")
        config.set("llm.ollama_url", data.ollama_url)
        config.set("network.relays", json.dumps(data.relays))

        config.save()

        return JSONResponse({"success": True, "message": "Setup complete"})
    except Exception as e:
        return JSONResponse({"success": False, "error": str(e)})
