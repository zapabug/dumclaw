"""
Dumclaw v2 - Web UI
Control Center with retro-futuristic design
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
import time
from datetime import datetime
from enum import Enum
from typing import Any, cast

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from nostr_sdk import SecretKey

from dumclaw.config import Config


class TierMode(Enum):
    DUM = "dum"
    AGENT = "agent"
    PRO = "pro"


TIER_COLORS = {
    TierMode.DUM: "#2d5a27",  # Tree green
    TierMode.AGENT: "#cc5500",  # Red orange
    TierMode.PRO: "#8b0000",  # Red
}


class RelayStatus:
    def __init__(self, url: str):
        self.url = url
        self.connected = False
        self.last_check = None
        self.latency_ms = None


class CronJob:
    def __init__(self, name: str, schedule: str, skill: str):
        self.name = name
        self.schedule = schedule
        self.skill = skill
        self.enabled = True
        self.last_run = None
        self.next_run = None
        self.status = "idle"


class StartupItem:
    def __init__(self, name: str, status: str = "pending"):
        self.name = name
        self.status = status  # pending, running, done, error


class DumclawWeb:
    """Web UI server for Dumclaw Control Center."""

    def __init__(self, host: str = "localhost", port: int = 8080):
        self.host = host
        self.port = port
        self.app = FastAPI(title="Dumclaw Control Center")
        self.websockets: list[WebSocket] = []
        self.tier = TierMode.DUM
        self.agent = None
        self.startup_sequence: list[StartupItem] = []
        self.relays: dict[str, RelayStatus] = {}
        self.cron_jobs: list[CronJob] = []
        self.conversation: list[dict[str, Any]] = []
        self._startup_complete = False
        self.logs: list[dict[str, Any]] = []
        self._max_logs = 100
        self._relay_manager: Any = None

        self._setup_routes()
        self._setup_default_relays()
        self._setup_default_cron_jobs()
        self._init_startup_sequence()

        # Startup sequence - Space launch style
        self.add_startup_item("Loading config", "running")
        Config.load()  # Just verify config loads
        self.add_startup_item("Loading config", "done")

        self.add_startup_item("Checking Nostr", "pending")
        self.add_startup_item("Ollama listening", "pending")

    async def _check_ollama_and_complete(self) -> None:
        """Check Ollama connectivity and complete startup sequence."""
        from dumclaw.llm import OllamaClient

        try:
            client = OllamaClient()
            models = client.list_local_models()
            self.log("INFO", f"Ollama connected - {len(models)} models available")
            self.update_startup_item("Ollama listening", "done")
            self.complete_startup()
            self.log("INFO", "ALL SYSTEMS CHECK ✓")
        except Exception as e:
            self.log("WARN", f"Ollama not available: {e}")
            self.update_startup_item("Ollama listening", "error")

    def _setup_static_files(self) -> None:
        """Setup static file serving for Vue SPA."""
        from pathlib import Path

        dist_path = Path(__file__).parent.parent.parent.parent / "frontend" / "dist"
        if not (dist_path.exists() and dist_path.is_dir()):
            return

        @self.app.get("/vue/{path:path}", response_model=None)
        async def serve_vue(path: str) -> Any:
            """Serve Vue app - serves index.html for SPA routes, or static files."""
            from pathlib import Path

            dist_path = Path(__file__).parent.parent.parent.parent / "frontend" / "dist"

            if path == "" or path == "/":
                index_path = dist_path / "index.html"
                if index_path.exists():
                    return FileResponse(str(index_path))
                return HTMLResponse("Not Found", status_code=404)

            file_path = dist_path / path
            if file_path.exists() and file_path.is_file():
                return FileResponse(str(file_path))

            index_path = dist_path / "index.html"
            if index_path.exists():
                return FileResponse(str(index_path))

            return HTMLResponse("Not Found", status_code=404)

        @self.app.get("/vue", response_model=None)
        async def serve_vue_root() -> Any:
            """Serve Vue app root."""
            dist_path = Path(__file__).parent.parent.parent.parent / "frontend" / "dist"
            index_path = dist_path / "index.html"
            if index_path.exists():
                return FileResponse(str(index_path))
            return HTMLResponse("Not Found", status_code=404)

        @self.app.get("/favicon.ico", response_model=None)
        async def serve_favicon() -> Any:
            """Serve favicon from Vue dist."""
            from pathlib import Path

            dist_path = Path(__file__).parent.parent.parent.parent / "frontend" / "dist"
            favicon_path = dist_path / "favicon.svg"
            if favicon_path.exists():
                return FileResponse(str(favicon_path), media_type="image/svg+xml")
            return HTMLResponse("Not Found", status_code=404)

    def _render_control_center(self) -> str:
        """Render embedded HTML fallback for control center."""
        return """<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Dumclaw Control Center</title>
    <style>
        body { font-family: monospace; background: #1a1a2e; color: #eee; padding: 20px; }
    </style>
</head>
<body>
    <h1>Dumclaw Control Center</h1>
    <p>Loading...</p>
</body>
</html>"""

    def _serve_vue_or_html(self) -> Any:
        """Serve Vue build if available, otherwise fall back to embedded HTML."""
        from pathlib import Path

        dist_path = Path(__file__).parent.parent.parent.parent / "frontend" / "dist"
        if dist_path.exists() and (dist_path / "index.html").exists():
            return FileResponse(str(dist_path / "index.html"))
        return HTMLResponse(self._render_control_center())

    def _get_dumclaw_hex(self) -> str | None:
        """Get Dumclaw's pubkey in hex format."""
        config = Config.load()

        npub: str | None = config.get("agent.npub")
        if not npub:
            npub = config.get("signing.user_pubkey")

        if not npub:
            return None

        if npub.startswith("npub1"):
            try:
                from nostr_sdk import PublicKey

                hex_val: str = PublicKey.parse(npub).to_hex()
                return hex_val
            except Exception:
                return None

        return npub

    async def _on_relay_event(self, event: dict[str, Any], sub_id: str, relay: str) -> None:
        """Handle events from relay - DMs and NIP-46 bunker requests."""
        try:
            kind = event.get("kind")

            if kind == 24133:
                self.log("INFO", f"Bunker request from {relay}")
                return

            if kind != 4:
                return

            sender = event.get("pubkey", "")
            encrypted_content = event.get("content", "")

            dumclaw_hex = self._get_dumclaw_hex()
            if dumclaw_hex and sender.lower() == dumclaw_hex.lower():
                return

            config = Config.load()
            signing_mode = config.get("signing.mode", "bot_keys")

            if signing_mode == "nip46":
                return

            nsec = config.get("agent.nsec")
            if not nsec:
                return

            sk = SecretKey.from_hex(nsec)
            from nostr_sdk import nip44_decrypt

            decrypted = nip44_decrypt(sk, sender, encrypted_content)

            if not self._is_sender_allowed(sender):
                return

            self.log("DM", f"DM from {sender[:16]}...")
            await self._process_dm_message(sender, decrypted)

        except Exception:
            pass

    def _is_sender_allowed(self, sender_hex: str) -> bool:
        """Check if sender is allowed to DM Dumclaw."""
        config = Config.load()

        # Normalize sender to lowercase
        sender_lower = sender_hex.lower()

        # Check admin_npub
        admin_npub = config.get("security.admin_npub")
        if admin_npub:
            if admin_npub.startswith("npub1"):
                try:
                    from nostr_sdk import PublicKey

                    admin_hex = PublicKey.parse(admin_npub).to_hex()
                    if admin_hex.lower() == sender_lower:
                        return True
                except Exception:
                    pass
            elif admin_npub.lower() == sender_lower:
                return True

        # Check allowed_npubs
        allowed_npubs = config.get("security.allowed_npubs", [])
        for npub in allowed_npubs:
            if npub.startswith("npub1"):
                try:
                    from nostr_sdk import PublicKey

                    hex_pk = PublicKey.parse(npub).to_hex()
                    if hex_pk.lower() == sender_lower:
                        return True
                except Exception:
                    pass
            elif npub.lower() == sender_lower:
                return True

        return False

    async def _process_dm_message(self, sender: str, message: str) -> None:
        """Process DM message through LLM."""
        print(f"[DM] Processing message from {sender[:16]}...: {message[:50]}...")
        # Add to conversation as user message
        self.conversation.append(
            {
                "role": "user",
                "content": f"[DM from {sender[:16]}...]: {message}",
                "timestamp": time.time(),
            }
        )
        # Broadcast update
        await self._broadcast_startup_async()
        # TODO: Route to LLM and get response

    def _init_startup_sequence(self) -> None:
        """Initialize empty startup sequence (space launch only)."""
        self.startup_sequence = []

    def add_startup_item(self, name: str, status: str = "done") -> None:
        """Add or update a startup item."""
        for item in self.startup_sequence:
            if item.name.lower() in name.lower() or name.lower() in item.name.lower():
                item.status = status
                self._broadcast_startup()
                return

        self.startup_sequence.append(StartupItem(name, status))
        self._broadcast_startup()

    def update_startup_item(self, name: str, status: str) -> None:
        """Update an existing startup item status and auto-advance."""
        for item in self.startup_sequence:
            if name.lower() in item.name.lower():
                item.status = status
                # Auto-advance to next pending item
                if status == "done":
                    for next_item in self.startup_sequence:
                        if next_item.status == "pending":
                            next_item.status = "running"
                            break
                self._broadcast_startup()
                return
        # Add new item if not found
        new_item = StartupItem(name, status)
        self.startup_sequence.append(new_item)
        self._broadcast_startup()

    def complete_startup(self) -> None:
        """Mark startup as complete and update all items."""
        for item in self.startup_sequence:
            if item.status == "running":
                item.status = "done"
        self._startup_complete = True
        self._broadcast_startup()
        self.log("INFO", "Dumclaw initialized")

    def log(self, level: str, message: str) -> None:
        """Add a log entry with timestamp and broadcast to WebSocket."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        entry = {
            "timestamp": timestamp,
            "level": level,
            "message": message,
        }
        self.logs.append(entry)
        if len(self.logs) > self._max_logs:
            self.logs = self.logs[-self._max_logs :]
        self._broadcast_log(entry)

    def _broadcast_log(self, entry: dict[str, Any]) -> None:
        """Broadcast a log entry to all WebSocket clients."""
        for ws in self.websockets:
            try:
                import asyncio

                asyncio.create_task(ws.send_json({"type": "log", "data": entry}))
            except Exception:
                pass

    def _broadcast_startup(self) -> None:
        """Broadcast startup sequence to all WebSocket clients."""
        items = [{"name": item.name, "status": item.status} for item in self.startup_sequence]
        for ws in self.websockets:
            try:
                import asyncio

                asyncio.create_task(ws.send_json({"action": "startup", "items": items}))
            except Exception:
                pass

    async def _broadcast_startup_async(self) -> None:
        """Async version for internal use."""
        items = [{"name": item.name, "status": item.status} for item in self.startup_sequence]
        for ws in self.websockets:
            try:
                await ws.send_json({"action": "startup", "items": items})
            except Exception:
                pass

    def get_startup_items(self) -> list[dict[str, Any]]:
        """Get current startup sequence."""
        return [{"name": item.name, "status": item.status} for item in self.startup_sequence]

    def _setup_default_relays(self) -> None:
        """Setup relay list from config or defaults."""
        from dumclaw.config import Config

        config = Config.load()
        relays = set()

        # Priority 1: signing.relays (from QR setup)
        signing_relays = config.get("signing.relays")
        if signing_relays:
            import json

            if isinstance(signing_relays, str):
                try:
                    signing_relays = json.loads(signing_relays)
                except json.JSONDecodeError:
                    signing_relays = None
            if isinstance(signing_relays, list):
                for r in signing_relays:
                    if isinstance(r, str):
                        relays.add(r.rstrip("/"))

        # Priority 2: network.relays
        if not relays:
            network_relays = config.get("network.relays") or config.get("network.relay")
            if network_relays:
                if isinstance(network_relays, str):
                    network_relays = [network_relays]
                for url in network_relays:
                    relays.add(url.rstrip("/") if isinstance(url, str) else url)

        # Priority 3: signing.nip46_relays
        if not relays:
            nip46_relays = config.get("signing.nip46_relays")
            if nip46_relays:
                if isinstance(nip46_relays, str):
                    nip46_relays = [nip46_relays]
                for url in nip46_relays:
                    relays.add(url.rstrip("/") if isinstance(url, str) else url)

        # Fallback to defaults
        if not relays:
            relays.update(["wss://relay.snort.social", "wss://relay.primal.net", "wss://nip17.com"])

        for url in relays:
            self.relays[url] = RelayStatus(url)

    def _setup_default_cron_jobs(self) -> None:
        """Setup default cron jobs."""
        self.cron_jobs = [
            CronJob("Daily Check-in", "0 9 * * *", "status_check"),
            CronJob("Memory Sync", "*/15 * * * *", "memory_sync"),
        ]

    def _setup_routes(self) -> None:
        """Setup FastAPI routes."""

        @self.app.get("/", response_model=None)
        async def root_redirect() -> Any:
            """Redirect root to Vue app."""
            from fastapi.responses import RedirectResponse

            return RedirectResponse("/vue")

        self._setup_static_files()

        @self.app.get("/api/status")
        async def get_status() -> dict[str, Any]:
            return self._get_status_json()

        @self.app.get("/api/session")
        async def get_session() -> dict[str, Any]:
            from dumclaw.runtime.session import get_session_manager

            manager = get_session_manager()
            return {"state": manager.get_state_value()}

        @self.app.post("/api/session/start")
        async def start_session() -> dict[str, Any]:
            from dumclaw.runtime.session import get_session_manager

            manager = get_session_manager()
            success = await manager.start_session()
            return {"success": success, "state": manager.get_state_value()}

        @self.app.post("/api/session/stop")
        async def stop_session() -> dict[str, Any]:
            from dumclaw.runtime.session import get_session_manager

            manager = get_session_manager()
            success = await manager.end_session()
            return {"success": success, "state": manager.get_state_value()}

        @self.app.get("/api/relays")
        async def get_relays() -> list[dict[str, Any]]:
            return self._get_relays_json()

        @self.app.post("/api/relays")
        async def add_relay(data: dict[str, Any]) -> JSONResponse:
            """Add a relay with connection test."""
            from dumclaw.config import Config

            url = data.get("url", "").strip()
            if not url:
                return JSONResponse({"success": False, "error": "No URL provided"})

            if not url.startswith("wss://") and not url.startswith("ws://"):
                url = "wss://" + url

            try:
                result = await self._test_relay_connection(url)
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

        @self.app.delete("/api/relays")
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

        @self.app.get("/api/cron-jobs")
        async def get_cron_jobs() -> list[dict[str, Any]]:
            return self._get_cron_jobs_json()

        @self.app.get("/api/startup")
        async def get_startup() -> JSONResponse:
            return JSONResponse({"items": self.get_startup_items()})

        @self.app.get("/api/logs")
        async def get_logs() -> JSONResponse:
            logs = self.logs[-50:]
            errors = [log for log in logs if log.get("level") in ("ERROR", "WARN")]
            others = [log for log in logs if log.get("level") not in ("ERROR", "WARN")]
            return JSONResponse({"logs": errors + others})

        @self.app.get("/api/npubs")
        async def get_npubs() -> JSONResponse:
            """Get npub info for toggle."""
            from dumclaw.config import Config

            config = Config.load()
            return JSONResponse(
                {
                    "dumclaw_npub": self._get_dumclaw_npub(),
                    "owner_npub": config.get("security.owner_npub"),
                    "allowed_npubs": config.get("security.allowed_npubs", []),
                    "active": "dumclaw",  # or "owner"
                }
            )

        @self.app.post("/api/npub/toggle")
        async def toggle_npub() -> JSONResponse:
            """Toggle between Dumclaw and owner npub."""
            self._npub_view = (
                "owner" if getattr(self, "_npub_view", "dumclaw") == "dumclaw" else "dumclaw"
            )
            return JSONResponse(
                {
                    "active": self._npub_view,
                    "npub": self._get_active_npub(),
                }
            )

        @self.app.post("/api/security/add-npub")
        async def add_npub(data: dict[str, Any]) -> JSONResponse:
            """Add an npub to allowed list (requires bunker permission in nip46 mode)."""
            npub = data.get("npub", "").strip()
            if not npub:
                return JSONResponse({"success": False, "error": "No npub provided"})

            approved, message = await self._request_bunker_permission("add_npub", npub)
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

        @self.app.post("/api/security/remove-npub")
        async def remove_npub(data: dict[str, Any]) -> JSONResponse:
            """Remove an npub from allowed list (requires bunker permission in nip46 mode)."""
            npub = data.get("npub", "").strip()

            approved, message = await self._request_bunker_permission("remove_npub", npub)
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

        @self.app.get("/api/system-stats")
        async def get_system_stats() -> dict[str, Any]:
            return self._get_system_stats_json()

        @self.app.get("/api/models")
        async def get_models() -> dict[str, Any]:
            return self._get_models_json()

        @self.app.post("/api/models/switch")
        async def switch_model(data: dict[str, Any]) -> dict[str, Any]:
            model = data.get("model")
            if not model:
                return {"success": False, "error": "No model specified"}
            success, error = self._switch_model(model)
            if success:
                return {"success": True, "model": model}
            return {"success": False, "error": f"Failed to switch model: {error}"}

        @self.app.get("/api/conversation")
        async def get_conversation() -> JSONResponse:
            return JSONResponse({"messages": list(reversed(self.conversation[-50:]))})

        @self.app.get("/api/memory/search")
        async def search_memory(q: str = "") -> JSONResponse:
            """Search memories by query."""
            if not q:
                return JSONResponse({"results": [], "query": q})
            try:
                from dumclaw.memory.encrypted_store import EncryptedMemoryStore

                store = EncryptedMemoryStore()

                results = await store.search_memories(q, limit=5)
                memories = []
                for memory, score in results:
                    memories.append(
                        {
                            "user": memory.get("user", ""),
                            "assistant": memory.get("assistant", ""),
                            "timestamp": memory.get("timestamp", ""),
                            "score": round(score, 2),
                        }
                    )
                return JSONResponse({"results": memories, "query": q})
            except Exception as e:
                return JSONResponse({"results": [], "query": q, "error": str(e)})

        @self.app.post("/api/message")
        async def send_message(data: dict[str, Any]) -> dict[str, Any]:
            message = data.get("message", "")
            if message:
                self.conversation.append(
                    {"role": "user", "content": message, "timestamp": datetime.now().isoformat()}
                )
                response = await self._process_message(message)
                response_content = (
                    response.get("content", "") if isinstance(response, dict) else str(response)
                )
                return {"success": True, "response": response_content}
            return {"success": False, "error": "Empty message"}

        @self.app.post("/api/tier")
        async def set_tier(data: dict[str, Any]) -> dict[str, Any]:
            """Switch tier and remember current model's position."""
            from dumclaw.config import Config

            tier = data.get("tier", "dum")
            try:
                new_tier = TierMode(tier.lower())

                # Save current model to old tier
                config = Config.load()
                old_tier = self.tier.value
                current_model = config.get(f"llm.model_{old_tier}") or config.get("llm.model", "")
                if current_model:
                    config.set(f"llm.model_{old_tier}", current_model)

                # Get new tier's model
                new_model = config.get(f"llm.model_{new_tier.value}", "")

                self.tier = new_tier

                return {
                    "success": True,
                    "tier": self.tier.value,
                    "model": new_model,
                }
            except ValueError:
                return {"success": False, "error": "Invalid tier"}

        @self.app.get("/api/cloud/settings")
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

        @self.app.post("/api/cloud/settings")
        async def save_cloud_settings(data: dict[str, Any]) -> dict[str, Any]:
            """Save cloud settings."""
            from dumclaw.config import Config

            config = Config.load()

            if "enabled" in data:
                config.set("cloud.enabled", bool(data["enabled"]))
            if "provider" in data:
                config.set("cloud.provider", data["provider"])
            if "endpoint" in data:
                config.set("cloud.endpoint", data["endpoint"])
            if "api_key" in data:
                config.set("cloud.api_key", data["api_key"])
            if "show_ollama_cloud" in data:
                config.set("cloud.show_ollama_cloud", bool(data["show_ollama_cloud"]))

            config.save()
            return {"success": True}

        @self.app.get("/api/cloud/test")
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
                # Test with a simple models list call
                response = requests.get(
                    f"{endpoint.rstrip('/')}/models", headers=headers, timeout=10
                )
                if response.status_code == 200:
                    return {"success": True, "models": response.json().get("data", [])}
                else:
                    return {"success": False, "error": f"Status {response.status_code}"}
            except Exception as e:
                return {"success": False, "error": str(e)}

        @self.app.get("/api/filters/settings")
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

        @self.app.post("/api/filters/settings")
        async def save_filters_settings(data: dict[str, Any]) -> dict[str, Any]:
            """Save filters settings."""
            from dumclaw.config import Config

            config = Config.load()

            if "kind_1" in data:
                config.set("filters.kind_1", bool(data["kind_1"]))
            if "kind_4" in data:
                config.set("filters.kind_4", bool(data["kind_4"]))
            if "kind_1059" in data:
                config.set("filters.kind_1059", bool(data["kind_1059"]))
            if "kinds" in data:
                config.set("filters.kinds", data["kinds"])

            config.save()
            return {"success": True}

        @self.app.get("/api/privacy/settings")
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

        @self.app.post("/api/privacy/settings")
        async def save_privacy_settings(data: dict[str, Any]) -> dict[str, Any]:
            """Save privacy settings."""
            from dumclaw.config import Config

            config = Config.load()

            if "shield_enabled" in data:
                config.set("privacy.shield_enabled", bool(data["shield_enabled"]))
            if "cloud_escalation" in data:
                config.set("privacy.cloud_escalation", bool(data["cloud_escalation"]))

            config.save()
            return {"success": True}

        @self.app.get("/api/skills/list")
        async def get_skills() -> JSONResponse:
            """Get list of available skills."""
            return JSONResponse(
                {
                    "skills": [
                        {
                            "name": "public_post",
                            "enabled": True,
                            "description": "Post publicly to Nostr",
                        },
                        {"name": "dm", "enabled": True, "description": "Send direct messages"},
                        {"name": "weather", "enabled": True, "description": "Get current weather"},
                        {
                            "name": "memory_search",
                            "enabled": True,
                            "description": "Search your memories",
                        },
                    ]
                }
            )

        @self.app.post("/api/skills/toggle")
        async def toggle_skill(data: dict[str, Any]) -> dict[str, Any]:
            """Toggle a skill on/off."""
            skill_name = data.get("name", "")
            enabled = data.get("enabled", True)
            return {"success": True, "skill": skill_name, "enabled": enabled}

        @self.app.websocket("/ws")
        async def websocket_endpoint(websocket: WebSocket) -> None:
            await websocket.accept()
            self.websockets.append(websocket)
            try:
                while True:
                    data = await websocket.receive_text()
                    await self._handle_ws_message(websocket, data)
            except WebSocketDisconnect:
                self.websockets.remove(websocket)

        @self.app.get("/api/setup/qr")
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

        @self.app.get("/api/setup/qr.png", response_model=None)
        async def get_setup_qr_image() -> Any:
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
                return JSONResponse({"error": "qrcode library not installed"}, status_code=500)

        @self.app.get("/api/setup/status")
        async def get_setup_status() -> JSONResponse:
            """Check setup connection status."""
            from dumclaw.setup.flow import SetupFlow

            setup = SetupFlow()
            setup._load_state()

            if setup.state:
                return JSONResponse(
                    {
                        "status": setup.state.status,
                        "bunker_pubkey": setup.state.bunker_pubkey,
                        "client_pubkey": setup.state.client_pubkey,
                    }
                )
            return JSONResponse({"status": "pending"})

        @self.app.post("/api/setup/wait")
        async def wait_for_bunker() -> JSONResponse:
            """Wait for bunker connection (long-poll)."""
            from dumclaw.setup.flow import SetupFlow

            setup = SetupFlow()
            setup._load_state()

            if not setup.state or not setup.keys:
                return JSONResponse({"success": False, "error": "No setup in progress"})

            try:
                bunker_pk = await setup.wait_for_connection(timeout=60)
                return JSONResponse(
                    {"success": True, "bunker_pubkey": bunker_pk, "status": "connected"}
                )
            except TimeoutError:
                return JSONResponse({"success": False, "error": "Timeout"})
            except Exception as e:
                return JSONResponse({"success": False, "error": str(e)})

        @self.app.post("/api/setup/complete")
        async def complete_setup() -> JSONResponse:
            """Complete the setup by initializing encryption key in bunker."""
            import json

            from dumclaw.network import connect_to_bunker
            from dumclaw.setup.flow import SetupFlow

            setup = SetupFlow()
            setup._load_state()

            if not setup.state or not setup.state.bunker_pubkey:
                return JSONResponse({"success": False, "error": "Not connected to bunker"})

            try:
                client = await connect_to_bunker(
                    bunker_pubkey=setup.state.bunker_pubkey,
                    relays=setup.state.relays,
                )

                user_pubkey = client.user_pubkey if client else None
                await client.disconnect() if client else None

                if not user_pubkey:
                    return JSONResponse({"success": False, "error": "Failed to get user pubkey"})

                state_file = setup.state_dir / "nip46_connection.json"
                with open(state_file, "w") as f:
                    json.dump(
                        {
                            "bunker_pubkey": setup.state.bunker_pubkey,
                            "user_pubkey": user_pubkey,
                            "relays": setup.state.relays,
                        },
                        f,
                    )

                return JSONResponse(
                    {"success": True, "message": "Encryption key initialized in bunker"}
                )
            except Exception as e:
                return JSONResponse({"success": False, "error": str(e)})

        @self.app.post("/api/dm")
        async def send_dm(data: dict[str, Any]) -> JSONResponse:
            """Send a DM via DMSkill (supports both NIP-46 bunker and bot_keys)."""
            from dumclaw.skills.dm import get_dm_skill

            recipient = data.get("recipient", "")
            message = data.get("message", "")

            if not message:
                return JSONResponse({"success": False, "error": "Missing message"})

            try:
                skill = get_dm_skill()
                result = await skill.execute(recipient=recipient, message=message)

                if result.success:
                    return JSONResponse({"success": True, "message": result.message})
                else:
                    return JSONResponse({"success": False, "error": result.message})
            except Exception as e:
                return JSONResponse({"success": False, "error": str(e)})

    async def _handle_ws_message(self, ws: WebSocket, data: str) -> None:
        """Handle WebSocket message."""
        try:
            msg = json.loads(data)
            action = msg.get("action")

            if action == "ping":
                await ws.send_json({"action": "pong", "time": time.time()})
            elif action == "status":
                await ws.send_json({"action": "status", "data": self._get_status_json()})
                await ws.send_json({"action": "startup", "items": self.get_startup_items()})
            elif action == "message":
                response = await self._process_message(msg.get("content", ""))
                response_content = (
                    response.get("content", "") if isinstance(response, dict) else str(response)
                )
                await ws.send_json({"action": "message", "response": response_content})
            elif action == "set_tier":
                tier = msg.get("tier", "dum")
                self.tier = TierMode(tier.lower())
                await ws.send_json({"action": "tier_changed", "tier": self.tier.value})
            elif action == "session_start":
                from dumclaw.runtime.session import get_session_manager

                manager = get_session_manager()
                await manager.start_session()
                await ws.send_json(manager.get_websocket_update())
            elif action == "session_stop":
                from dumclaw.runtime.session import get_session_manager

                manager = get_session_manager()
                await manager.end_session()
                await ws.send_json(manager.get_websocket_update())
            elif action == "session_state":
                from dumclaw.runtime.session import get_session_manager

                manager = get_session_manager()
                await ws.send_json(manager.get_websocket_update())
        except json.JSONDecodeError:
            pass

    async def _request_bunker_permission(self, action: str, data: str) -> tuple[bool, str]:
        """
        Request permission from bunker for a security-sensitive action.

        Args:
            action: Name of the action (e.g., 'add_npub', 'remove_npub')
            data: Data involved in the action

        Returns:
            Tuple of (approved, message)
        """
        from dumclaw.config import Config

        config = Config.load()
        if config.get("signing.mode") != "nip46":
            return True, "bot_keys mode"

        bunker_pubkey = config.get("signing.bunker_pubkey")
        if not bunker_pubkey:
            return False, "No bunker configured"

        try:
            from dumclaw.network.nip46_client import connect_to_bunker

            relays = config.get("signing.relays")
            bunker = await connect_to_bunker(
                bunker_pubkey,
                config.get("signing.bunker_secret"),
                relays,
            )
            if not bunker:
                return False, "Could not connect to bunker"

            approved, message = await bunker.request_permission(action, data)
            await bunker.disconnect()
            return approved, message
        except Exception as e:
            return False, f"Bunker error: {e}"

    async def _process_message(self, message: str) -> dict[str, Any]:
        """Process a user message through the agent or direct Ollama."""
        import json

        from dumclaw.config import Config
        from dumclaw.skills import (
            execute_skill,
            get_tools_functions,
            initialize_skills,
        )

        config = Config.load()
        tier = self.tier.value
        model = config.get(f"llm.model_{tier}") or config.get("llm.model", "granite4:1b")

        initialize_skills()
        tools = get_tools_functions()

        llm_client: OllamaClient | CustomLLMClient | None = None
        is_custom_endpoint = False

        if self.agent and self.agent.llm_client:
            llm_client = self.agent.llm_client
        else:
            cloud_enabled = config.get("cloud.enabled", False)
            cloud_endpoint = config.get("cloud.endpoint", "")
            cloud_api_key = config.get("cloud.api_key", "")

            if tier == "pro" and cloud_enabled and cloud_endpoint:
                try:
                    from dumclaw.llm.custom import CustomLLMClient

                    llm_client = CustomLLMClient(cloud_endpoint, cloud_api_key or None)
                    is_custom_endpoint = True
                except Exception as e:
                    return {
                        "content": f"Failed to initialize cloud client: {str(e)}",
                        "type": "error",
                    }
            else:
                try:
                    from dumclaw.llm.ollama import OllamaClient

                    llm_client = OllamaClient()
                except Exception as e:
                    return {"content": f"Failed to initialize LLM: {str(e)}", "type": "error"}

        messages = [
            {"role": "system", "content": self._get_system_prompt()},
            {"role": "user", "content": message},
        ]

        self.log("LLM", f"Sending to {model}...")

        try:
            max_tool_calls = 5
            tool_call_count = 0

            while tool_call_count < max_tool_calls:
                if llm_client is None:
                    return {"content": "No LLM client available", "type": "error"}
                result = cast(Any, llm_client).chat(
                    model=model,
                    messages=messages,
                    tools=tools if tools else None,
                )

                if is_custom_endpoint:
                    response_content = result["message"]["content"]
                    tool_calls = result.get("tool_calls", [])
                else:
                    response_content = result.message.content
                    tool_calls = getattr(result.message, "tool_calls", []) or []

                if not tool_calls:
                    break

                tool_call_count += 1

                for tool_call in tool_calls:
                    if is_custom_endpoint:
                        func_name = tool_call["function"]["name"]
                        func_args = tool_call["function"]["arguments"]
                    else:
                        func_name = tool_call.function.name
                        func_args = tool_call.function.arguments

                    if isinstance(func_args, str):
                        func_args = json.loads(func_args)

                    self.log("SKILL", f"Executing {func_name}...")
                    skill_result = await execute_skill(func_name, **func_args)
                    self.log("SKILL", f"{func_name}: {'OK' if skill_result.success else 'FAIL'}")

                    messages.append(
                        cast(
                            dict[str, Any],
                            {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [tool_call],
                            },
                        )
                    )
                    messages.append(
                        {
                            "role": "tool",
                            "tool_name": func_name,
                            "content": skill_result.message,
                        }
                    )

            self.conversation.append(
                {
                    "role": "assistant",
                    "content": response_content,
                    "timestamp": datetime.now().isoformat(),
                }
            )

            self.log("LLM", "Response received")
            return {"content": response_content, "type": "response"}
        except Exception as e:
            self.log("ERROR", f"LLM error: {e}")
            return {"content": f"Error: {str(e)}", "type": "error"}

    def _get_system_prompt(self) -> str:
        """Get system prompt based on tier."""
        from dumclaw.skills import get_tools_functions, initialize_skills

        initialize_skills()
        tool_funcs = get_tools_functions()
        tool_list = (
            "\n".join([f"- {f.__name__}: {f.__doc__ or 'No description'}" for f in tool_funcs])
            if tool_funcs
            else "(no tools available)"
        )

        tier_prompts = {
            TierMode.DUM: f"""You are Dumclaw in MINIMAL mode.
You have access to Nostr tools. Use them when needed.

Available tools:
{tool_list}

NOSTR RULES:
- ALWAYS confirm Nostr actions: "DM sent. Done!" or "Admin set. Done!"
- DMs can only go to your follows (people you follow on Nostr)
- If no recipient specified, DM goes to your admin (yourself)
- Include hints when asking for user input

Be extremely concise - under 50 words per response.""",
            TierMode.AGENT: f"""You are Dumclaw in AGENT mode.
Semi-autonomous AI assistant with Nostr tools.

Available tools:
{tool_list}

NOSTR RULES:
- ALWAYS confirm Nostr actions: "DM sent. Done!" or "Note posted. Done!"
- DMs can only go to your follows (people you follow on Nostr)
- If no recipient specified, DM goes to your admin
- Include hints when asking for input

Be helpful but concise - under 100 words.""",
            TierMode.PRO: f"""You are Dumclaw in PRO mode.
Full-featured AI with Nostr tools and cloud escalation.

Available tools:
{tool_list}

NOSTR RULES:
- ALWAYS confirm Nostr actions: "DM sent. Done!" or "Note posted. Done!"
- DMs can only go to your follows
- If no recipient specified, DM goes to your admin
- Include helpful hints

Privacy shield is active.""",
        }
        return tier_prompts.get(self.tier, tier_prompts[TierMode.DUM])

    def _get_status_json(self) -> dict[str, Any]:
        """Get current status as JSON."""
        from dumclaw.config import Config
        from dumclaw.skills import SKILLS_REGISTRY

        config = Config.load()

        view = getattr(self, "_npub_view", "dumclaw")
        active_npub = self._get_active_npub()
        owner_npub = config.get("security.owner_npub")

        return {
            "name": self.agent.config.get("agent.name", "Dumclaw") if self.agent else "Dumclaw",
            "tier": self.tier.value,
            "tier_color": TIER_COLORS.get(self.tier, "#333"),
            "model": config.get(f"llm.model_{self.tier.value}")
            or config.get("llm.model", "unknown"),
            "npub": active_npub,
            "npub_view": view,
            "npub_label": "You" if view == "owner" else "Dumclaw",
            "dumclaw_npub": self._get_dumclaw_npub(),
            "owner_npub": owner_npub,
            "owner_npub_short": f"{owner_npub[:8]}...{owner_npub[-6:]}" if owner_npub else None,
            "has_owner": bool(owner_npub),
            "signing_mode": self.agent.config.get("signing.mode", "bot_keys")
            if self.agent
            else "unknown",
            "uptime": self._get_uptime(),
            "memory_entries": self._get_memory_count(),
            "memory_encrypted": self._get_memory_encryption_status(),
            "skills_active": len(SKILLS_REGISTRY),
        }

    def _get_system_stats_json(self) -> dict[str, Any]:
        """Get system stats as JSON."""
        try:
            import psutil

            ram_percent = psutil.virtual_memory().percent
            cpu_percent = psutil.cpu_percent(interval=0.1)
        except ImportError:
            ram_percent = 0
            cpu_percent = 0

        # Get GPU stats
        gpu_percent = 0.0
        vram_used = 0.0
        vram_total = 0.0
        has_gpu = False

        try:
            from dumclaw.llm.provider import check_nvidia_smi

            vram_total = check_nvidia_smi()
            if vram_total > 0:
                has_gpu = True

                # Get VRAM usage using same approach as provider.py
                vram_used_mb = 0.0

                # Try pynvml first (like provider.py)
                try:
                    import pynvml

                    pynvml.nvmlInit()
                    handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                    info = pynvml.nvmlDeviceGetMemoryInfo(handle)
                    vram_used_mb = info.used / (1024**2)
                    pynvml.nvmlShutdown()
                except Exception:
                    pass

                # Fallback to nvidia-smi if pynvml failed
                if vram_used_mb == 0.0:
                    import shutil

                    nvidia_smi = shutil.which("nvidia-smi")
                    if not nvidia_smi:
                        for path in ["/usr/bin/nvidia-smi", "/usr/local/bin/nvidia-smi"]:
                            if __import__("os").path.exists(path):
                                nvidia_smi = path
                                break

                    if nvidia_smi:
                        try:
                            import subprocess

                            result = subprocess.run(
                                [
                                    nvidia_smi,
                                    "--query-gpu=memory.used",
                                    "--format=csv,noheader,nounits",
                                ],
                                capture_output=True,
                                text=True,
                                timeout=5,
                            )
                            if result.returncode == 0:
                                vram_used_mb = float(result.stdout.strip())
                        except Exception:
                            pass

                # Convert to GB for consistency
                vram_used = round(vram_used_mb / 1024, 1)
                vram_total = check_nvidia_smi()
                gpu_percent = (
                    round((vram_used_mb / (vram_total * 1024)) * 100, 1) if vram_total > 0 else 0
                )
        except Exception:
            pass

        # Check LLM status
        llm_ready = getattr(self.agent, "_llm_ready", False) if self.agent else False
        llm_model = self.agent.config.get("llm.model", "--") if self.agent else "--"

        return {
            "ram": round(ram_percent, 1),
            "cpu": round(cpu_percent, 1),
            "gpu": gpu_percent,
            "vram_used": round(vram_used, 1),
            "vram_total": round(vram_total, 1),
            "has_gpu": has_gpu,
            "time": datetime.now().strftime("%H:%M:%S"),
            "llm_ready": llm_ready,
            "llm_model": llm_model,
        }

    def _get_models_json(self) -> dict[str, Any]:
        """Get available models filtered by tier and settings."""
        try:
            from dumclaw.config import Config
            from dumclaw.llm.ollama import OllamaClient

            config = Config.load()
            tier = self.tier.value
            show_ollama_cloud = config.get("cloud.show_ollama_cloud", False)
            cloud_enabled = config.get("cloud.enabled", False)
            cloud_endpoint = config.get("cloud.endpoint", "")

            client = OllamaClient()

            # Get local models (always)
            local_models = client.list_local_models()

            # Get cloud models if PRO tier and enabled
            cloud_models = []
            custom_models = []

            if tier == "pro" and show_ollama_cloud:
                cloud_models = client.list_cloud_models()

            # Get custom endpoint models if PRO tier and cloud enabled
            if tier == "pro" and cloud_enabled and cloud_endpoint:
                try:
                    from dumclaw.llm.custom import CustomLLMClient

                    cloud_api_key = config.get("cloud.api_key", "")
                    custom_client = CustomLLMClient(cloud_endpoint, cloud_api_key or None)
                    custom_models = custom_client.list_models()
                except Exception:
                    pass

            # Combine models
            all_models = local_models + cloud_models + custom_models
            model_names = [m.get("name", "") for m in all_models if m.get("name")]

            # Get current model for this tier
            current_model = config.get(f"llm.model_{tier}", "")
            if not current_model:
                current_model = config.get("llm.model", "")

            # If no current model, use first available
            if not current_model and model_names:
                current_model = model_names[0]

            return {
                "current": current_model,
                "models": model_names,
                "has_cloud_models": len(cloud_models) > 0,
                "has_custom_models": len(custom_models) > 0,
                "tier": tier,
            }
        except Exception as e:
            return {
                "current": "",
                "models": [],
                "error": str(e),
                "has_cloud_models": False,
                "tier": self.tier.value,
            }

    def _switch_model(self, model: str) -> tuple[bool, str]:
        """Switch the active model for current tier."""
        try:
            from dumclaw.config import Config

            config = Config.load()
            tier = self.tier.value

            # Save to tier-specific key
            config.set(f"llm.model_{tier}", model)
            # Also update general model key
            config.set("llm.model", model)
            config.save()

            # Reset LLM client if exists
            if hasattr(self, "_llm_client"):
                self._llm_client = None

            return True, ""
        except Exception as e:
            return False, str(e)

    def _get_npub_short(self) -> str:
        """Get shortened npub."""
        return self._get_active_npub()

    def _get_dumclaw_npub(self) -> str | None:
        """Get Dumclaw's own npub (in npub format)."""
        hex_pk: str | None = None
        if self.agent and self.agent.config:
            hex_pk = self.agent.config.get("agent.npub")
        if not hex_pk:
            from dumclaw.config import Config

            config = Config.load()
            hex_pk = config.get("agent.npub")

        if not hex_pk:
            return None

        if hex_pk.startswith("npub1"):
            return hex_pk

        try:
            from nostr_sdk import PublicKey

            pk = PublicKey.parse(hex_pk)
            bech32: str = pk.to_bech32()
            return bech32
        except Exception:
            return hex_pk

    def _get_active_npub(self) -> str:
        """Get the currently displayed npub (shortened)."""
        view = getattr(self, "_npub_view", "dumclaw")

        if view == "admin":
            from dumclaw.config import Config

            config = Config.load()
            npub = config.get("security.admin_npub")
        else:
            npub = self._get_dumclaw_npub()

        if npub:
            return f"{npub[:8]}...{npub[-6:]}"
        return "Not set"

    def _get_uptime(self) -> str:
        """Get uptime string."""
        if not hasattr(self, "_start_time"):
            self._start_time = time.time()
        elapsed = int(time.time() - self._start_time)
        hours, remainder = divmod(elapsed, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours}h {minutes}m {seconds}s"

    def _get_memory_count(self) -> int:
        """Get the number of memories stored."""
        try:
            from pathlib import Path

            from dumclaw.memory.encrypted_store import EncryptedMemoryStore

            store = EncryptedMemoryStore()
            memory_dir: Path = getattr(store, "memory_dir", Path("."))
            conn = sqlite3.connect(str(memory_dir / "index.db"))
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM memory_index")
            row: tuple[int, ...] | None = cursor.fetchone()
            count: int = row[0] if row else 0
            conn.close()
            return count
        except Exception:
            return 0

    def _get_memory_encryption_status(self) -> str:
        """Get memory encryption status."""
        try:
            from dumclaw.memory.encrypted_store import EncryptedMemoryStore

            store = EncryptedMemoryStore()
            nip46_signer = getattr(store, "_nip46_signer", None)
            key_loaded = getattr(store, "_key_loaded", False)
            if nip46_signer:
                return "bunker"
            elif key_loaded:
                return "local"
            else:
                return "unlocked"
        except Exception:
            return "error"

    async def _test_relay_connection(self, url: str) -> dict[str, Any]:
        """Test if a relay can be connected to using websocat."""

        url = url.rstrip("/")
        try:
            proc = await asyncio.create_subprocess_exec(
                "websocat",
                "-t",
                "--textmode",
                url,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                await asyncio.wait_for(proc.communicate(input=b""), timeout=5)
            except TimeoutError:
                proc.kill()
                return {"success": True}
            if proc.returncode is None:
                return {"success": True}
            return {"success": proc.returncode == 0}
        except FileNotFoundError:
            return {"success": True, "error": "websocat not installed (added anyway)"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _get_relays_json(self) -> list[dict[str, Any]]:
        """Get relays status as JSON."""
        result: list[dict[str, Any]] = []

        # Get status from relay manager if available
        if self._relay_manager:
            try:
                relay_status = self._relay_manager.get_status()
                for url, conn_status in relay_status.items():
                    result.append(
                        {
                            "url": url,
                            "connected": conn_status.get("connected", False),
                            "error": conn_status.get("error"),
                        }
                    )
                    # Sync back to self.relays
                    if url in self.relays:
                        self.relays[url].connected = conn_status.get("connected", False)
                return result
            except Exception:
                pass

        # Fallback to self.relays with their current status
        return [
            {
                "url": url,
                "connected": status.connected,
                "error": None,
            }
            for url, status in self.relays.items()
        ]

    def _get_cron_jobs_json(self) -> list[dict[str, Any]]:
        """Get cron jobs as JSON."""
        return [
            {
                "name": job.name,
                "schedule": job.schedule,
                "skill": job.skill,
                "enabled": job.enabled,
                "last_run": job.last_run.isoformat() if job.last_run else None,
                "next_run": job.next_run.isoformat() if job.next_run else None,
                "status": job.status,
            }
            for job in self.cron_jobs
        ]

    def run(self) -> None:
        """Run the web server."""
        from dumclaw.network.client_relay import start_client_relay, stop_client_relay

        async def start_relays() -> None:
            try:
                self.log("INFO", "Starting relay manager...")
                self._relay_manager = await start_client_relay()
                if self._relay_manager:
                    self._relay_manager.add_handler(self._on_relay_event)
                    self.log("INFO", "Relay manager started - listening for events")
                    for url in list(self._relay_manager.relays):
                        if url not in self.relays:
                            self.relays[url] = RelayStatus(url)
                    await asyncio.sleep(2)
                    any_connected = False
                    for url, conn in self._relay_manager.get_status().items():
                        if conn.get("connected"):
                            any_connected = True
                            self.relays[url].connected = True
                            self.log("INFO", f"Relay connected: {url}")
                        else:
                            self.relays[url].connected = False
                            self.log("WARN", f"Relay failed: {url}")
                    if any_connected:
                        self.update_startup_item("Checking Nostr", "done")
                        self.add_startup_item("Ollama listening", "running")
                        await self._check_ollama_and_complete()
                    else:
                        self.log("WARN", "No relays connected - Nostr unavailable")
                else:
                    self.log("ERROR", "Relay manager failed to start")
            except Exception as e:
                self.log("ERROR", f"Relay startup failed: {e}")

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(start_relays())

        try:
            self.log("INFO", f"Web UI starting on {self.host}:{self.port}")
            uvicorn.run(self.app, host=self.host, port=self.port, log_level="info")
        finally:
            loop.run_until_complete(stop_client_relay())
            self.log("INFO", "Web UI stopped")


def start_web(host: str = "localhost", port: int = 8080, agent: Any = None) -> None:
    """Start the web UI server."""
    web = DumclawWeb(host=host, port=port)
    if agent:
        web.set_agent(agent)  # type: ignore[attr-defined]
    web.run()


if __name__ == "__main__":
    start_web()
