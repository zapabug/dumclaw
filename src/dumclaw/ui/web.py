"""
Dumclaw v2 - Web UI
Control Center with retro-futuristic design
"""

import asyncio
import json
import sqlite3
import time
from datetime import datetime
from enum import Enum
from typing import Any

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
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
        self.conversation: list[dict] = []
        self._startup_complete = False
        self.logs: list[dict] = []
        self._max_logs = 100
        self._relay_manager = None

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

    def _setup_vue_static(self):
        """Setup static file serving for Vue build."""
        from pathlib import Path

        dist_path = Path(__file__).parent.parent.parent.parent / "frontend" / "dist"
        if dist_path.exists() and dist_path.is_dir():
            self.app.mount(
                "/assets", StaticFiles(directory=str(dist_path / "assets")), name="assets"
            )

    def _serve_vue_or_html(self):
        """Serve Vue build if available, otherwise fall back to embedded HTML."""
        from pathlib import Path

        dist_path = Path(__file__).parent.parent.parent.parent / "frontend" / "dist"
        if dist_path.exists() and (dist_path / "index.html").exists():
            return FileResponse(str(dist_path / "index.html"))
        return HTMLResponse(self._render_control_center())

    def _get_dumclaw_hex(self) -> str | None:
        """Get Dumclaw's pubkey in hex format."""
        config = Config.load()

        # Try agent.npub first
        npub = config.get("agent.npub")
        if not npub:
            # Try signing.user_pubkey for nip46 mode
            npub = config.get("signing.user_pubkey")

        if not npub:
            return None

        # Convert to hex if npub format
        if npub.startswith("npub1"):
            try:
                from nostr_sdk import PublicKey

                return PublicKey.from_bech32(npub).to_hex()
            except Exception:
                return None

        return npub

    async def _on_relay_event(self, event: dict, sub_id: str, relay: str):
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

            self.log("DM", f"From {sender[:16]}...")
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

                    admin_hex = PublicKey.from_bech32(admin_npub).to_hex()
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

                    hex_pk = PublicKey.from_bech32(npub).to_hex()
                    if hex_pk.lower() == sender_lower:
                        return True
                except Exception:
                    pass
            elif npub.lower() == sender_lower:
                return True

        return False

    async def _process_dm_message(self, sender: str, message: str):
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
        await self.broadcast({"action": "conversation_update", "messages": self.conversation[-5:]})
        # TODO: Route to LLM and get response

    def _init_startup_sequence(self):
        """Initialize empty startup sequence (space launch only)."""
        self.startup_sequence = []

    def add_startup_item(self, name: str, status: str = "done"):
        """Add or update a startup item."""
        for item in self.startup_sequence:
            if item.name.lower() in name.lower() or name.lower() in item.name.lower():
                item.status = status
                self._broadcast_startup()
                return

        self.startup_sequence.append(StartupItem(name, status))
        self._broadcast_startup()

    def update_startup_item(self, name: str, status: str):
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

    def complete_startup(self):
        """Mark startup as complete and update all items."""
        for item in self.startup_sequence:
            if item.status == "running":
                item.status = "done"
        self._startup_complete = True
        self._broadcast_startup()
        self.log("INFO", "Dumclaw initialized")

    def log(self, level: str, message: str):
        """Add a log entry with timestamp."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        entry = {
            "timestamp": timestamp,
            "level": level,
            "message": message,
        }
        self.logs.append(entry)
        if len(self.logs) > self._max_logs:
            self.logs = self.logs[-self._max_logs :]

    def _broadcast_startup(self):
        """Broadcast startup sequence to all WebSocket clients."""
        items = [{"name": item.name, "status": item.status} for item in self.startup_sequence]
        for ws in self.websockets:
            try:
                import asyncio

                if asyncio.iscoroutinefunction(ws.send_json):
                    asyncio.create_task(ws.send_json({"action": "startup", "items": items}))
                else:
                    ws.send_json({"action": "startup", "items": items})
            except Exception:
                pass

    async def _broadcast_startup_async(self):
        """Async version for internal use."""
        items = [{"name": item.name, "status": item.status} for item in self.startup_sequence]
        for ws in self.websockets:
            try:
                await ws.send_json({"action": "startup", "items": items})
            except Exception:
                pass

    def get_startup_items(self) -> list[dict]:
        """Get current startup sequence."""
        return [{"name": item.name, "status": item.status} for item in self.startup_sequence]

    def _setup_default_relays(self):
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

    def _setup_default_cron_jobs(self):
        """Setup default cron jobs."""
        self.cron_jobs = [
            CronJob("Daily Check-in", "0 9 * * *", "status_check"),
            CronJob("Memory Sync", "*/15 * * * *", "memory_sync"),
        ]

    def _setup_routes(self):
        """Setup FastAPI routes."""

        self._setup_vue_static()

        @self.app.get("/")
        async def root():
            return self._serve_vue_or_html()

        @self.app.get("/api/status")
        async def get_status():
            return self._get_status_json()

        @self.app.get("/api/session")
        async def get_session():
            from dumclaw.runtime.session import get_session_manager

            manager = get_session_manager()
            return {"state": manager.get_state_value()}

        @self.app.post("/api/session/start")
        async def start_session():
            from dumclaw.runtime.session import get_session_manager

            manager = get_session_manager()
            success = await manager.start_session()
            return {"success": success, "state": manager.get_state_value()}

        @self.app.post("/api/session/stop")
        async def stop_session():
            from dumclaw.runtime.session import get_session_manager

            manager = get_session_manager()
            success = await manager.end_session()
            return {"success": success, "state": manager.get_state_value()}

        @self.app.get("/api/relays")
        async def get_relays():
            return self._get_relays_json()

        @self.app.post("/api/relays")
        async def add_relay(data: dict):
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
                    relays = config.get("network.relays", [])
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
        async def remove_relay(url: str):
            """Remove a relay."""
            from dumclaw.config import Config

            if not url:
                return JSONResponse({"success": False, "error": "No URL provided"})

            config = Config.load()
            relays = config.get("network.relays", [])
            if isinstance(relays, str):
                import json

                relays = json.loads(relays)
            if isinstance(relays, list) and url in relays:
                relays.remove(url)
                config.set("network.relays", relays)
                config.save()

            return JSONResponse({"success": True, "relays": relays})

        @self.app.get("/api/cron-jobs")
        async def get_cron_jobs():
            return self._get_cron_jobs_json()

        @self.app.get("/api/startup")
        async def get_startup():
            return JSONResponse({"items": self.get_startup_items()})

        @self.app.get("/api/logs")
        async def get_logs():
            logs = self.logs[-50:]
            errors = [log for log in logs if log.get("level") in ("ERROR", "WARN")]
            others = [log for log in logs if log.get("level") not in ("ERROR", "WARN")]
            return JSONResponse({"logs": errors + others})

        @self.app.get("/api/npubs")
        async def get_npubs():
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
        async def toggle_npub():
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
        async def add_npub(data: dict):
            """Add an npub to allowed list (requires bunker permission in nip46 mode)."""
            npub = data.get("npub", "").strip()
            if not npub:
                return JSONResponse({"success": False, "error": "No npub provided"})

            approved, message = await self._request_bunker_permission("add_npub", npub)
            if not approved:
                return JSONResponse({"success": False, "error": f"Bunker denied: {message}"})

            from dumclaw.config import Config

            config = Config.load()
            allowed = config.get("security.allowed_npubs", [])

            if npub not in allowed:
                allowed.append(npub)
                config.set("security.allowed_npubs", allowed)
                config.save()

            return JSONResponse({"success": True, "allowed_npubs": allowed})

        @self.app.post("/api/security/remove-npub")
        async def remove_npub(data: dict):
            """Remove an npub from allowed list (requires bunker permission in nip46 mode)."""
            npub = data.get("npub", "").strip()

            approved, message = await self._request_bunker_permission("remove_npub", npub)
            if not approved:
                return JSONResponse({"success": False, "error": f"Bunker denied: {message}"})

            from dumclaw.config import Config

            config = Config.load()
            allowed = config.get("security.allowed_npubs", [])

            if npub in allowed:
                allowed.remove(npub)
                config.set("security.allowed_npubs", allowed)
                config.save()

            return JSONResponse({"success": True, "allowed_npubs": allowed})

        @self.app.get("/api/system-stats")
        async def get_system_stats():
            return self._get_system_stats_json()

        @self.app.get("/api/models")
        async def get_models():
            return self._get_models_json()

        @self.app.post("/api/models/switch")
        async def switch_model(data: dict):
            model = data.get("model")
            if not model:
                return {"success": False, "error": "No model specified"}
            success, error = self._switch_model(model)
            if success:
                return {"success": True, "model": model}
            return {"success": False, "error": f"Failed to switch model: {error}"}

        @self.app.get("/api/conversation")
        async def get_conversation():
            return JSONResponse({"messages": list(reversed(self.conversation[-50:]))})

        @self.app.get("/api/memory/search")
        async def search_memory(q: str = ""):
            """Search memories by query."""
            if not q:
                return JSONResponse({"results": [], "query": q})
            try:
                from dumclaw.memory.embedding import get_embedder
                from dumclaw.memory.encrypted_store import EncryptedMemoryStore

                store = EncryptedMemoryStore()
                embedder = get_embedder()

                results = await store.search_memories(q, embedder=embedder, limit=5)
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
        async def send_message(data: dict):
            message = data.get("message", "")
            if message:
                self.conversation.append(
                    {"role": "user", "content": message, "timestamp": datetime.now().isoformat()}
                )
                response = await self._process_message(message)
                return {"success": True, "response": response}
            return {"success": False, "error": "Empty message"}

        @self.app.post("/api/tier")
        async def set_tier(data: dict):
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
        async def get_cloud_settings():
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
        async def save_cloud_settings(data: dict):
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
        async def test_cloud_connection():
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
        async def get_filters_settings():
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
        async def save_filters_settings(data: dict):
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
        async def get_privacy_settings():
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
        async def save_privacy_settings(data: dict):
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
        async def get_skills():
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
        async def toggle_skill(data: dict):
            """Toggle a skill on/off."""
            skill_name = data.get("name", "")
            enabled = data.get("enabled", True)
            return {"success": True, "skill": skill_name, "enabled": enabled}

        @self.app.websocket("/ws")
        async def websocket_endpoint(websocket: WebSocket):
            await websocket.accept()
            self.websockets.append(websocket)
            try:
                while True:
                    data = await websocket.receive_text()
                    await self._handle_ws_message(websocket, data)
            except WebSocketDisconnect:
                self.websockets.remove(websocket)

        @self.app.get("/api/setup/qr")
        async def get_setup_qr():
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

        @self.app.get("/api/setup/qr.png")
        async def get_setup_qr_image():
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
                img.save(buf, format="PNG")
                buf.seek(0)

                from fastapi.responses import Response

                return Response(content=buf.read(), media_type="image/png")

            except ImportError:
                return JSONResponse({"error": "qrcode library not installed"}, status_code=500)

        @self.app.get("/api/setup/status")
        async def get_setup_status():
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
        async def wait_for_bunker():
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
        async def complete_setup():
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

                # Save connection state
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
        async def send_dm(data: dict):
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

    async def _handle_ws_message(self, ws: WebSocket, data: str):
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
                await ws.send_json({"action": "message", "response": response})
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

        llm_client = None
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

        try:
            max_tool_calls = 5
            tool_call_count = 0

            while tool_call_count < max_tool_calls:
                result = llm_client.chat(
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

                    skill_result = await execute_skill(func_name, **func_args)

                    messages.append(
                        {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [tool_call],
                        }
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

            return {"content": response_content, "type": "response"}
        except Exception as e:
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
            "skills_active": len([j for j in self.cron_jobs if j.enabled]),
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
                # Try to get VRAM usage
                import subprocess

                result = subprocess.run(
                    [
                        "nvidia-smi",
                        "--query-gpu=memory.used,memory.total",
                        "--format=csv,noheader,nounits",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if result.returncode == 0:
                    used_str, total_str = result.stdout.strip().split(",")
                    vram_used = float(used_str.strip()) / 1024
                    vram_total = float(total_str.strip()) / 1024
                    gpu_percent = round((vram_used / vram_total) * 100, 1) if vram_total > 0 else 0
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
        hex_pk = None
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
            return pk.to_bech32()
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
            from dumclaw.memory.encrypted_store import EncryptedMemoryStore

            store = EncryptedMemoryStore()
            conn = sqlite3.connect(str(store.memory_dir / "index.db"))
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM memory_index")
            count = cursor.fetchone()[0]
            conn.close()
            return count
        except Exception:
            return 0

    def _get_memory_encryption_status(self) -> str:
        """Get memory encryption status."""
        try:
            from dumclaw.memory.encrypted_store import EncryptedMemoryStore

            store = EncryptedMemoryStore()
            if store._nip46_signer:
                return "bunker"
            elif store._key_loaded:
                return "local"
            else:
                return "unlocked"
        except Exception:
            return "error"

    async def _test_relay_connection(self, url: str) -> dict:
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
                await asyncio.wait_for(proc.communicate(input=b"", timeout=5), timeout=5)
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

    def _get_relays_json(self) -> list[dict]:
        """Get relays status as JSON."""
        result = []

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

    def _get_cron_jobs_json(self) -> list[dict]:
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

    def _render_control_center(self) -> str:
        """Render the control center HTML."""
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>DUMCLAW CONTROL CENTER</title>
    <style>
        @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700&family=Orbitron:wght@400;500;700&display=swap');

        :root {{
            --bg-dark: #0a0a0a;
            --bg-panel: #111111;
            --bg-panel-light: #1a1a1a;
            --border: #2a2a2a;
            --border-glow: #3a3a3a;
            --text-primary: #e0e0e0;
            --text-secondary: #888;
            --text-dim: #555;
            --green: #2d5a27;
            --green-glow: #4a8a42;
            --orange: #cc5500;
            --orange-glow: #ff7722;
            --red: #8b0000;
            --red-glow: #cc2200;
            --gold: #b8860b;
            --purple: #6b3fa0;
        }}

        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}

        body {{
            font-family: 'JetBrains Mono', monospace;
            background: var(--bg-dark);
            color: var(--text-primary);
            min-height: 100vh;
            overflow-x: hidden;
        }}

        /* Scanline effect */
        body::before {{
            content: '';
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: repeating-linear-gradient(
                0deg,
                rgba(0, 0, 0, 0.1),
                rgba(0, 0, 0, 0.1) 1px,
                transparent 1px,
                transparent 2px
            );
            pointer-events: none;
            z-index: 9999;
        }}

        /* Main Container */
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }}

        /* Header */
        .header {{
            text-align: center;
            margin-bottom: 30px;
            padding: 20px;
            border: 1px solid var(--border);
            background: linear-gradient(180deg, var(--bg-panel) 0%, var(--bg-dark) 100%);
        }}

        .header h1 {{
            font-family: 'Orbitron', sans-serif;
            font-size: 2.5rem;
            letter-spacing: 0.5em;
            color: var(--text-primary);
            text-shadow: 0 0 20px rgba(255,255,255,0.2);
            margin-bottom: 10px;
        }}

        .header .subtitle {{
            font-size: 0.7rem;
            color: var(--text-dim);
            letter-spacing: 0.3em;
        }}

        /* Ambient Lighting - Tier Colors */
        :root {{
            --ambient-dum: #A8E6A1;
            --ambient-agent: #FFEC3B;
            --ambient-pro: #C97A3A;
        }}

        /* Ambient glow around all panels */
        .main-grid .panel {{
            transition: box-shadow 0.5s ease;
        }}

        body.tier-dum .main-grid .panel {{
            box-shadow: 0 0 8px rgba(168, 230, 161, 0.3), inset 0 0 8px rgba(168, 230, 161, 0.1);
            border-color: rgba(168, 230, 161, 0.3);
        }}

        body.tier-agent .main-grid .panel {{
            box-shadow: 0 0 8px rgba(255, 236, 59, 0.3), inset 0 0 8px rgba(255, 236, 59, 0.1);
            border-color: rgba(255, 236, 59, 0.3);
        }}

        body.tier-pro .main-grid .panel {{
            box-shadow: 0 0 8px rgba(201, 122, 58, 0.3), inset 0 0 8px rgba(201, 122, 58, 0.1);
            border-color: rgba(201, 122, 58, 0.3);
        }}

        /* Ambient top/bottom bars */
        body::before,
        body::after {{
            content: '';
            position: fixed;
            left: 0;
            right: 0;
            height: 5px;
            z-index: 1000;
            transition: background 0.5s ease;
        }}

        body.tier-dum::before {{
            top: 0;
            background: linear-gradient(90deg, transparent, var(--ambient-dum), transparent);
        }}

        body.tier-dum::after {{
            bottom: 0;
            background: linear-gradient(90deg, transparent, var(--ambient-dum), transparent);
        }}

        body.tier-agent::before {{
            top: 0;
            background: linear-gradient(90deg, transparent, var(--ambient-agent), transparent);
        }}

        body.tier-agent::after {{
            bottom: 0;
            background: linear-gradient(90deg, transparent, var(--ambient-agent), transparent);
        }}

        body.tier-pro::before {{
            top: 0;
            background: linear-gradient(90deg, transparent, var(--ambient-pro), transparent);
        }}

        body.tier-pro::after {{
            bottom: 0;
            background: linear-gradient(90deg, transparent, var(--ambient-pro), transparent);
        }}

        /* Tier Slider */
        .tier-slider {{
            grid-area: tier;
            display: flex;
            flex-direction: column;
            justify-content: center;
            gap: 0;
            padding: 0;
        }}

        .tier-option {{
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
            padding: 15px;
            cursor: pointer;
            transition: all 0.2s;
            border-bottom: 1px solid var(--border);
            color: var(--text-dim);
        }}

        .tier-option:last-child {{
            border-bottom: none;
        }}

        .tier-option:hover {{
            background: var(--bg-panel-light);
        }}

        .tier-option.active {{
            background: var(--bg-panel-light);
        }}

        .tier-option.active[data-tier="dum"] {{
            color: var(--ambient-dum);
        }}

        .tier-option.active[data-tier="agent"] {{
            color: var(--ambient-agent);
        }}

        .tier-option.active[data-tier="pro"] {{
            color: var(--ambient-pro);
        }}

        .tier-label {{
            font-family: 'Orbitron', sans-serif;
            font-size: 0.8rem;
            letter-spacing: 0.2em;
        }}

        .tier-indicator {{
            font-size: 0.6rem;
            opacity: 0;
            transition: opacity 0.2s;
        }}

        .tier-option.active .tier-indicator {{
            opacity: 1;
        }}

        /* Status Bar */
        .status-bar {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 15px 20px;
            background: var(--bg-panel);
            border: 1px solid var(--border);
            margin-bottom: 20px;
            font-size: 0.8rem;
        }}

        .status-item {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}

        /* Startup Dot */
        .startup-dot {{
            width: 8px;
            height: 8px;
            border-radius: 50%;
            display: inline-block;
            margin-right: 8px;
            vertical-align: middle;
        }}

        .startup-dot.listening {{
            background: var(--gold);
            box-shadow: 0 0 10px var(--gold);
            animation: pulse-dot 1.5s ease-in-out infinite;
        }}

        .startup-dot.running {{
            background: var(--gold);
            box-shadow: 0 0 10px var(--gold);
            animation: pulse-dot 1s ease-in-out infinite;
        }}

        .startup-dot.done {{
            background: var(--green);
            box-shadow: 0 0 10px var(--green-glow);
        }}

        .startup-dot.confirmed {{
            background: var(--green);
            box-shadow: 0 0 8px var(--green-glow);
            animation: none;
        }}

        .startup-dot.error {{
            background: var(--red);
            box-shadow: 0 0 10px var(--red-glow);
        }}

        /* Session Dot */
        .session-dot {{
            width: 8px;
            height: 8px;
            border-radius: 50%;
            display: inline-block;
            margin-right: 8px;
            vertical-align: middle;
        }}

        .session-dot.dot-idle {{
            background: var(--gold);
            opacity: 0.6;
        }}

        .session-dot.dot-active {{
            background: var(--green);
            box-shadow: 0 0 10px var(--green-glow);
            animation: pulse-dot 1.5s ease-in-out infinite;
        }}

        .session-dot.dot-warming {{
            background: var(--gold);
            box-shadow: 0 0 10px var(--gold);
            animation: pulse-dot 0.5s ease-in-out infinite;
        }}

        .session-dot.dot-cooling {{
            background: var(--text-dim);
            opacity: 0.4;
        }}

        /* Session Text Morphing */
        .morph-idle {{
            color: var(--text-dim);
        }}

        .morph-active {{
            color: var(--green);
            text-shadow: 0 0 8px var(--green-glow);
        }}

        .morph-warming {{
            color: var(--gold);
            animation: blink-text 0.5s ease-in-out infinite;
        }}

        .morph-cooling {{
            color: var(--text-dim);
            opacity: 0.6;
        }}

        @keyframes blink-text {{
            0%, 100% {{ opacity: 1; }}
            50% {{ opacity: 0.3; }}
        }}

        @keyframes pulse-dot {{
            0%, 100% {{ opacity: 1; transform: scale(1); }}
            50% {{ opacity: 0.6; transform: scale(0.9); }}
        }}

        /* Main Grid */
        .main-grid {{
            display: grid;
            grid-template-columns: 1fr 120px 1fr;
            grid-template-rows: auto auto;
            grid-template-areas:
                "monitor tier relay"
                "overview overview overview"
                "conversation conversation cron";
            gap: 20px;
            margin-bottom: 20px;
        }}

        /* Panels */
        .panel {{
            background: var(--bg-panel);
            border: 1px solid var(--border);
            padding: 20px;
        }}

        .panel-header {{
            font-family: 'Orbitron', sans-serif;
            font-size: 0.9rem;
            color: var(--text-secondary);
            letter-spacing: 0.2em;
            margin-bottom: 15px;
            padding-bottom: 10px;
            border-bottom: 1px solid var(--border);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}

        .panel-header .icon {{
            font-size: 1rem;
        }}

        /* System Monitor */
        .system-monitor {{
            grid-area: monitor;
            padding: 15px;
        }}

        .monitor-graph {{
            background: var(--bg-dark);
            border: 1px solid var(--border);
            border-radius: 4px;
            margin-bottom: 12px;
            overflow: hidden;
        }}

        .monitor-graph canvas {{
            display: block;
            width: 100%;
            height: auto;
        }}

        .monitor-legend {{
            display: flex;
            justify-content: space-between;
            font-size: 0.7rem;
            font-family: 'JetBrains Mono', monospace;
        }}

        .legend-item {{
            padding: 4px 8px;
            border-radius: 3px;
            background: var(--bg-panel-light);
        }}

        .legend-item.ram {{
            color: var(--green);
        }}

        .legend-item.cpu {{
            color: var(--orange);
        }}

        .legend-item.vram {{
            color: #9966cc;
        }}

        .legend-item.llm {{
            color: var(--text-dim);
        }}

        .legend-item.llm.loading {{
            color: var(--gold);
            animation: pulse 1s ease-in-out infinite;
        }}

        .legend-item.llm.ready {{
            color: var(--green);
        }}

        .legend-item.llm.error {{
            color: var(--red);
        }}

        .legend-item.time {{
            color: var(--text-secondary);
        }}

        /* Relay Status */
        .relay-content {{
            display: flex;
            flex-direction: column;
            gap: 10px;
        }}

        .relay-empty {{
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 10px;
            opacity: 0.5;
        }}

        .relay-item {{
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 10px;
            background: var(--bg-panel-light);
            border: 1px solid var(--border);
            border-radius: 4px;
        }}

        .relay-info {{
            flex: 1;
            min-width: 0;
        }}

        .relay-url {{
            color: var(--text-primary);
            font-size: 0.75rem;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}

        .relay-indicator {{
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: var(--text-dim);
            flex-shrink: 0;
        }}

        .relay-indicator.connected {{
            background: var(--green);
            box-shadow: 0 0 8px var(--green-glow);
        }}

        .relay-indicator.error {{
            background: var(--red);
            box-shadow: 0 0 8px var(--red-glow);
        }}

        /* System Overview */
        .system-overview {{
            grid-column: 1 / -1;
        }}

        .overview-content {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 20px;
        }}

        .overview-stat {{
            text-align: center;
            padding: 15px;
            background: var(--bg-panel-light);
            border: 1px solid var(--border);
        }}

        .npub-toggle:hover {{
            background: var(--bg-panel-hover);
        }}

        .npub-label {{
            font-size: 0.65rem;
            color: var(--gold);
            letter-spacing: 0.1em;
            text-transform: uppercase;
            margin-bottom: 2px;
            display: none;
        }}

        .overview-stat .value {{
            font-family: 'Orbitron', sans-serif;
            font-size: 1.5rem;
            color: var(--text-primary);
            margin-bottom: 5px;
        }}

        .overview-stat .label {{
            font-size: 0.65rem;
            color: var(--text-dim);
            letter-spacing: 0.1em;
            text-transform: uppercase;
        }}

        .memory-status {{
            font-size: 0.6rem;
            margin-top: 4px;
            padding: 2px 6px;
            border-radius: 3px;
            display: inline-block;
        }}

        .memory-status.encrypted {{
            color: var(--success);
        }}

        .memory-status.warning {{
            color: var(--warning);
            animation: blink 2s infinite;
        }}

        /* Model Selector */
        .model-selector {{
            position: relative;
            cursor: pointer;
        }}

        .model-dropdown {{
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
        }}

        .model-current {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.9rem;
            color: var(--text-primary);
            max-width: 120px;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }}

        .model-arrow {{
            font-size: 0.6rem;
            color: var(--text-dim);
            transition: transform 0.2s;
        }}

        .model-selector:hover .model-arrow {{
            color: var(--gold);
        }}

        .model-list {{
            display: none;
            position: absolute;
            top: 100%;
            left: 0;
            right: 0;
            background: var(--bg-panel);
            border: 1px solid var(--border);
            border-top: none;
            max-height: 200px;
            overflow-y: auto;
            z-index: 100;
        }}

        .model-list.open {{
            display: block;
        }}

        .model-item {{
            padding: 10px 15px;
            font-size: 0.75rem;
            font-family: 'JetBrains Mono', monospace;
            color: var(--text-secondary);
            border-bottom: 1px solid var(--border);
            cursor: pointer;
            transition: background 0.2s;
        }}

        .model-item:last-child {{
            border-bottom: none;
        }}

        .model-item:hover {{
            background: var(--bg-panel-light);
            color: var(--text-primary);
        }}

        .model-item.active {{
            color: var(--green);
            background: rgba(45, 90, 39, 0.1);
        }}

        .model-item.loading {{
            color: var(--gold);
            font-style: italic;
        }}

        /* Cron Jobs */
        .cron-jobs {{
            grid-column: 1 / -1;
        }}

        .cron-tabs {{
            display: flex;
            gap: 5px;
            margin-bottom: 15px;
        }}

        .cron-tab {{
            padding: 8px 16px;
            background: var(--bg-panel-light);
            border: 1px solid var(--border);
            color: var(--text-secondary);
            font-size: 0.7rem;
            cursor: pointer;
            transition: all 0.2s;
        }}

        .cron-tab:hover, .cron-tab.active {{
            background: var(--border-glow);
            color: var(--text-primary);
        }}

        .cron-list {{
            display: flex;
            flex-direction: column;
            gap: 10px;
        }}

        .cron-item {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 12px 15px;
            background: var(--bg-panel-light);
            border: 1px solid var(--border);
            font-size: 0.75rem;
        }}

        .cron-item-info {{
            display: flex;
            flex-direction: column;
            gap: 4px;
        }}

        .cron-item-name {{
            color: var(--text-primary);
            font-weight: 500;
        }}

        .cron-item-schedule {{
            color: var(--text-dim);
            font-size: 0.65rem;
        }}

        .cron-item-status {{
            display: flex;
            align-items: center;
            gap: 15px;
        }}

        .cron-badge {{
            padding: 4px 10px;
            font-size: 0.6rem;
            text-transform: uppercase;
            letter-spacing: 0.1em;
        }}

        .cron-badge.idle {{
            background: var(--bg-panel);
            color: var(--text-dim);
            border: 1px solid var(--border);
        }}

        .cron-badge.running {{
            background: var(--green);
            color: white;
        }}

        .cron-toggle {{
            width: 40px;
            height: 20px;
            background: var(--bg-panel);
            border: 1px solid var(--border);
            border-radius: 10px;
            cursor: pointer;
            position: relative;
        }}

        .cron-toggle.active {{
            background: var(--green);
            border-color: var(--green);
        }}

        .cron-toggle::after {{
            content: '';
            position: absolute;
            top: 2px;
            left: 2px;
            width: 14px;
            height: 14px;
            background: var(--text-dim);
            border-radius: 50%;
            transition: all 0.2s;
        }}

        .cron-toggle.active::after {{
            left: 22px;
            background: white;
        }}

        /* Mode Toggle */
        .mode-toggle {{
            display: flex;
            justify-content: center;
            gap: 20px;
            margin: 30px 0;
        }}

        /* Conversation Panel */
        .conversation.panel {{
            grid-column: 1 / -1;
        }}

        .conversation.panel .panel-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}

        .toggle-btn {{
            background: none;
            border: none;
            color: var(--text-dim);
            cursor: pointer;
            font-size: 0.8rem;
            padding: 4px 8px;
        }}

        .toggle-btn:hover {{
            color: var(--gold);
        }}

        .memory-search-inline {{
            display: flex;
            gap: 8px;
            align-items: center;
        }}

        .memory-search-inline .memory-search-input {{
            width: 200px;
            padding: 4px 10px;
            background: var(--bg-panel-light);
            border: 1px solid var(--border);
            color: var(--text-primary);
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.7rem;
        }}

        .memory-search-inline .memory-search-btn {{
            padding: 4px 8px;
            background: var(--bg-panel-light);
            border: 1px solid var(--border);
            color: var(--text-dim);
            cursor: pointer;
        }}

        .memory-search-inline .memory-search-btn:hover {{
            border-color: var(--gold);
            color: var(--gold);
        }}

        /* Conversation Panel Layout */
        .conversation.panel {{
            display: flex;
            flex-direction: column;
            height: 300px;
            padding: 0;
        }}

        .conversation.panel .panel-header {{
            padding: 15px 20px;
            border-bottom: 1px solid var(--border);
            flex-shrink: 0;
        }}

        .messages {{
            flex: 1;
            overflow-y: auto;
            padding: 15px;
            display: flex;
            flex-direction: column;
            gap: 10px;
        }}

        .messages.collapsed {{
            display: none;
        }}

        .input-area {{
            display: flex;
            gap: 10px;
            padding: 15px 20px;
            border-top: 1px solid var(--border);
            background: var(--bg-panel);
            flex-shrink: 0;
        }}

        .message-input {{
            flex: 1;
            padding: 10px 15px;
            background: var(--bg-dark);
            border: 1px solid var(--border);
            color: var(--text-primary);
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.85rem;
        }}

        .message-input:focus {{
            outline: none;
            border-color: var(--border-glow);
        }}

        .message-input::placeholder {{
            color: var(--text-dim);
        }}

        .send-btn {{
            padding: 10px 20px;
            background: var(--border-glow);
            border: 1px solid var(--border);
            color: var(--text-primary);
            font-family: 'Orbitron', sans-serif;
            font-size: 0.75rem;
            letter-spacing: 0.1em;
            cursor: pointer;
            transition: all 0.2s;
        }}

        .send-btn:hover {{
            background: var(--text-dim);
        }}

        .message {{
            padding: 12px 15px;
            font-size: 0.85rem;
            line-height: 1.4;
            border-radius: 4px;
            border: 1px solid var(--border);
        }}

        .message.user {{
            background: var(--bg-panel);
            border-left: 3px solid var(--green);
            align-self: flex-start;
            max-width: 80%;
        }}

        .message.assistant {{
            background: rgba(107, 63, 160, 0.15);
            border-left: 3px solid var(--purple);
            align-self: flex-end;
            max-width: 80%;
        }}

        .memory-search-header {{
            padding: 10px 15px;
            background: rgba(0, 255, 0, 0.1);
            border-bottom: 1px solid var(--border);
            font-size: 0.75rem;
            color: var(--success);
        }}

        .memory-result {{
            padding: 12px 15px;
            border-bottom: 1px solid var(--border);
            background: rgba(0, 255, 0, 0.05);
        }}

        .memory-result-you {{
            color: var(--text-primary);
            font-size: 0.8rem;
            margin-bottom: 5px;
        }}

        .memory-result-assistant {{
            color: var(--purple);
            font-size: 0.8rem;
            margin-bottom: 5px;
        }}

        .memory-result-time {{
            font-size: 0.65rem;
            color: var(--text-dim);
        }}

        .message .role {{
            font-size: 0.65rem;
            color: var(--text-dim);
            text-transform: uppercase;
            letter-spacing: 0.1em;
            margin-bottom: 5px;
        }}

        /* Settings Button */
        .settings-btn {{
            position: fixed;
            top: 20px;
            right: 20px;
            width: 50px;
            height: 50px;
            background: var(--bg-panel);
            border: 1px solid var(--border);
            color: var(--text-secondary);
            font-size: 1.5rem;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: all 0.2s;
        }}

        .settings-btn:hover {{
            background: var(--border-glow);
            color: var(--text-primary);
        }}

        /* Settings Modal - Old School Stereo Fixtures */
        .modal-overlay {{
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.8);
            display: none;
            align-items: center;
            justify-content: center;
            z-index: 1000;
        }}

        .modal-overlay.active {{
            display: flex;
        }}

        .modal {{
            width: 600px;
            max-height: 80vh;
            background: var(--bg-panel);
            border: 2px solid var(--border);
            overflow: hidden;
        }}

        .modal-header {{
            padding: 20px;
            background: var(--bg-panel-light);
            border-bottom: 1px solid var(--border);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}

        .modal-title {{
            font-family: 'Orbitron', sans-serif;
            font-size: 0.9rem;
            letter-spacing: 0.2em;
            color: var(--text-secondary);
        }}

        .modal-close {{
            background: none;
            border: none;
            color: var(--text-dim);
            font-size: 1.5rem;
            cursor: pointer;
        }}

        .modal-close:hover {{
            color: var(--text-primary);
        }}

        .modal-tabs {{
            display: flex;
            border-bottom: 1px solid var(--border);
            background: var(--bg-dark);
        }}

        .modal-tab {{
            flex: 1;
            padding: 12px;
            background: none;
            border: none;
            color: var(--text-dim);
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.7rem;
            letter-spacing: 0.1em;
            cursor: pointer;
            transition: all 0.2s;
        }}

        .modal-tab:hover, .modal-tab.active {{
            background: var(--bg-panel);
            color: var(--text-primary);
        }}

        .modal-tab.active {{
            border-bottom: 2px solid var(--gold);
        }}

        .modal-content {{
            padding: 20px;
            max-height: 400px;
            overflow-y: auto;
        }}

        .settings-group {{
            margin-bottom: 20px;
        }}

        .settings-group-title {{
            font-size: 0.7rem;
            color: var(--text-dim);
            letter-spacing: 0.1em;
            margin-bottom: 10px;
            text-transform: uppercase;
        }}

        .settings-item {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 10px 0;
            border-bottom: 1px solid var(--border);
        }}

        .settings-label {{
            font-size: 0.8rem;
            color: var(--text-secondary);
        }}

        .settings-value {{
            font-size: 0.75rem;
            color: var(--text-dim);
        }}

        .settings-input {{
            padding: 8px 12px;
            background: var(--bg-dark);
            border: 1px solid var(--border);
            color: var(--text-primary);
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.75rem;
            width: 200px;
        }}

        .settings-input:focus {{
            outline: none;
            border-color: var(--border-glow);
        }}

        /* Knob controls like old stereo */
        .knob-control {{
            display: flex;
            align-items: center;
            gap: 15px;
        }}

        .knob {{
            width: 40px;
            height: 40px;
            background: linear-gradient(135deg, var(--bg-panel-light) 0%, var(--bg-dark) 100%);
            border: 2px solid var(--border);
            border-radius: 50%;
            position: relative;
            cursor: pointer;
        }}

        .knob::after {{
            content: '';
            position: absolute;
            top: 50%;
            left: 50%;
            width: 2px;
            height: 12px;
            background: var(--text-dim);
            transform: translate(-50%, -80%);
        }}

        .knob-value {{
            font-size: 0.7rem;
            color: var(--text-secondary);
            min-width: 50px;
        }}

        /* Setup Modal */
        .setup-step {{
            padding: 20px 0;
        }}

        .qr-loading {{
            padding: 60px;
            color: var(--text-dim);
            font-size: 0.8rem;
        }}

        .setup-btn:hover {{
            background: var(--border-glow);
            border-color: var(--gold);
        }}

        .setup-btn.connected {{
            color: var(--green);
            border-color: var(--green);
        }}

        /* Responsive */
        @media (max-width: 900px) {{
            .main-grid {{
                grid-template-columns: 1fr 1fr;
                grid-template-areas:
                    "monitor relay"
                    "tier tier"
                    "overview overview"
                    "conversation conversation"
                    "cron cron";
            }}

            .tier-slider {{
                flex-direction: row;
                justify-content: center;
                padding: 10px 0;
            }}

            .tier-option {{
                border-bottom: none;
                border-right: 1px solid var(--border);
                padding: 10px 20px;
            }}

            .tier-option:last-child {{
                border-right: none;
            }}

            .overview-content {{
                grid-template-columns: repeat(2, 1fr);
            }}

            .header h1 {{
                font-size: 1.5rem;
                letter-spacing: 0.2em;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <!-- Header -->
        <header class="header">
            <h1>DUMCLAW</h1>
            <div class="subtitle">LOCAL AI AGENT PLATFORM v2.0</div>
        </header>

        <!-- Status Bar -->
        <div class="status-bar">
            <div class="status-item">
                <span class="session-dot dot-idle" id="session-dot"></span>
                <span class="morph-idle" id="session-text">SESSION IDLE</span>
            </div>
            <div class="status-item">
                <span>TIER: <span id="current-tier">DUM</span></span>
            </div>
            <div class="status-item">
                <span id="uptime">UP: 0h 0m 0s</span>
            </div>
        </div>

        <!-- Main Grid -->
        <div class="main-grid">
            <!-- System Monitor -->
            <div class="panel system-monitor">
                <div class="panel-header">
                    <span>SYSTEM MONITOR</span>
                    <span class="icon">[SYS]</span>
                </div>
                <div class="monitor-graph">
                    <canvas id="system-graph" width="380" height="80"></canvas>
                </div>
                <div class="monitor-legend">
                    <span class="legend-item ram">RAM <span id="ram-pct">--</span></span>
                    <span class="legend-item cpu">CPU <span id="cpu-pct">--</span></span>
                    <span class="legend-item vram" id="vram-legend" style="display:none;">VRAM <span id="vram-pct">--</span></span>
                    <span class="legend-item time" id="sys-time">--:--:--</span>
                </div>
            </div>

            <!-- Relay Status -->
            <div class="panel relay-status" style="grid-area: relay;" id="relay-status-panel">
                <div class="panel-header">
                    <span>RELAY STATUS</span>
                    <span class="icon" id="relay-header-count">[OK]</span>
                </div>
                <div class="relay-content" id="relay-list">
                    <div class="relay-empty" id="relay-empty">
                        <div class="relay-indicator connected"></div>
                        <div class="relay-info">
                            <div class="relay-url">All relays OK</div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- System Overview -->
            <div class="panel system-overview" style="grid-area: overview;">
                <div class="panel-header">
                    <span>SYSTEM OVERVIEW</span>
                    <span class="icon">[INFO]</span>
                </div>
                <div class="overview-content">
                    <div class="overview-stat model-selector">
                        <div class="model-dropdown" id="model-dropdown">
                            <span class="model-current" id="stat-model">--</span>
                            <span class="model-arrow">▼</span>
                        </div>
                        <div class="label">Model</div>
                        <div class="model-list" id="model-list">
                            <!-- Populated by JS -->
                        </div>
                    </div>
                    <div class="overview-stat">
                        <div class="value" id="stat-memory">0</div>
                        <div class="label">Memory</div>
                        <div class="memory-status" id="memory-status"></div>
                    </div>
                    <div class="overview-stat">
                        <div class="value" id="stat-skills">{len(self.cron_jobs)}</div>
                        <div class="label">Skills</div>
                    </div>
                    <div class="overview-stat npub-toggle" id="npub-container" style="cursor: pointer;">
                        <div class="npub-label" id="npub-label">Dumclaw</div>
                        <div class="value" id="stat-npub">--</div>
                        <div class="label">Npub</div>
                    </div>
                </div>
            </div>

            <!-- Tier Slider -->
            <div class="panel tier-slider" id="tier-slider">
                <div class="tier-option" data-tier="dum">
                    <span class="tier-label">DUM</span>
                    <span class="tier-indicator">▲</span>
                </div>
                <div class="tier-option" data-tier="agent">
                    <span class="tier-label">AGENT</span>
                </div>
                <div class="tier-option" data-tier="pro">
                    <span class="tier-label">PRO</span>
                    <span class="tier-indicator">▼</span>
                </div>
            </div>

            <!-- Conversation -->
            <div class="panel conversation" id="conversation-panel" style="grid-area: conversation;">
                <div class="panel-header">
                    <span>CONVERSATION</span>
                    <div class="memory-search-inline">
                        <input type="text" class="memory-search-input" id="memory-search-input" placeholder="Search memories..." />
                        <button class="memory-search-btn" id="memory-search-btn">🔍</button>
                    </div>
                </div>
                <div class="messages" id="messages">
                    <!-- Messages here -->
                </div>
                <div class="input-area">
                    <input type="text" class="message-input" id="message-input" placeholder="Send a message..." />
                    <button class="send-btn" id="send-btn">SEND</button>
                </div>
            </div>

            <!-- Cron Jobs -->
            <div class="panel cron-jobs" style="grid-area: cron;">
                <div class="panel-header">
                    <span>CRON JOBS</span>
                    <span class="icon">[SCH]</span>
                </div>
                <div class="cron-tabs">
                    <button class="cron-tab active">ALL</button>
                    <button class="cron-tab">ENABLED</button>
                    <button class="cron-tab">DISABLED</button>
                    <button class="cron-tab" style="margin-left: auto; color: var(--gold);">+ ADD</button>
                </div>
                <div class="cron-list" id="cron-list">
                    <!-- Populated by JS -->
                </div>
            </div>
        </div>
    </div>

    <!-- Settings Button -->
    <button class="settings-btn" id="settings-btn">⚙</button>

    <!-- Setup Modal (QR Code) -->
    <div class="modal-overlay" id="setup-overlay">
        <div class="modal" style="max-width: 500px;">
            <div class="modal-header">
                <span class="modal-title">▣ BUNKER SETUP ▣</span>
                <button class="modal-close" id="setup-close">×</button>
            </div>
            <div class="modal-content" id="setup-content">
                <div class="setup-step" id="setup-step-1">
                    <p style="text-align: center; color: var(--text-secondary); margin-bottom: 20px;">
                        Scan this QR code with your NIP-46 bunker app to secure your memories.
                    </p>
                    <div id="qr-container" style="text-align: center; margin: 20px 0;">
                        <div class="qr-loading">Generating QR code...</div>
                    </div>
                    <p style="text-align: center; color: var(--text-dim); font-size: 0.75rem;">
                        The bunker will generate and store your encryption key.
                    </p>
                </div>
                <div class="setup-step" id="setup-step-2" style="display: none;">
                    <div class="setup-status" style="text-align: center; padding: 40px 0;">
                        <div class="status-icon" style="font-size: 3rem; margin-bottom: 20px;">⏳</div>
                        <p style="color: var(--text-primary); margin-bottom: 10px;">Waiting for bunker...</p>
                        <p style="color: var(--text-dim); font-size: 0.8rem;">Make sure your bunker app is open and connected.</p>
                    </div>
                </div>
                <div class="setup-step" id="setup-step-3" style="display: none;">
                    <div class="setup-success" style="text-align: center; padding: 40px 0;">
                        <div class="status-icon" style="font-size: 3rem; margin-bottom: 20px;">🔒</div>
                        <p style="color: var(--green); margin-bottom: 10px;">Bunker Connected!</p>
                        <p style="color: var(--text-dim); font-size: 0.8rem;">Your memories will be encrypted with your bunker's key.</p>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <!-- Settings Modal -->
    <div class="modal-overlay" id="modal-overlay">
        <div class="modal">
            <div class="modal-header">
                <span class="modal-title">▣ SYSTEM CONFIGURATION ▣</span>
                <button class="modal-close" id="modal-close">×</button>
            </div>
            <div class="modal-tabs">
                <button class="modal-tab active" data-tab="relays">RELAYS</button>
                <button class="modal-tab" data-tab="filters">FILTERS</button>
                <button class="modal-tab" data-tab="bunker">BUNKER</button>
                <button class="modal-tab" data-tab="cloud">CLOUD</button>
                <button class="modal-tab" data-tab="privacy">PRIVACY</button>
                <button class="modal-tab" data-tab="skills">SKILLS</button>
                <button class="modal-tab" data-tab="logs">LOGS</button>
            </div>
            <div class="modal-content" id="modal-content">
                <!-- Tab content loaded dynamically -->
            </div>
        </div>
    </div>

    <script>
        // Helper functions
        function formatRelayName(url) {{
            let name = url.replace('wss://', '').replace('ws://', '');
            name = name.replace(/\brelay[-.]*/gi, '');
            name = name.replace(/^www\\./, '');
            return name.replace(/\\/$/, '').replace(/\\.$/, '');
        }}

        // WebSocket connection
        let ws = null;
        const statusDot = document.getElementById('status-dot');
        const statusText = document.getElementById('status-text');
        const uptimeEl = document.getElementById('uptime');

        function connect() {{
            const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            ws = new WebSocket(`${{protocol}}//${{window.location.host}}/ws`);

            ws.onopen = () => {{
                statusDot.className = 'startup-dot listening';
                statusText.textContent = 'LISTENING';
                updateStatus();
            }};

            ws.onclose = () => {{
                statusDot.className = 'startup-dot error';
                statusText.textContent = 'OFFLINE';
                setTimeout(connect, 3000);
            }};

            ws.onerror = () => {{
                statusDot.className = 'startup-dot error';
                statusText.textContent = 'ERROR';
            }};

            ws.onmessage = (event) => {{
                try {{
                    const msg = JSON.parse(event.data);
                    if (msg.action === 'status') {{
                        updateUI(msg.data);
                    }} else if (msg.action === 'message') {{
                        addMessage('assistant', msg.response.content);
                    }} else if (msg.action === 'startup') {{
                        updateStartup(msg.items);
                    }} else if (msg.action === 'session_state') {{
                        applySessionState(msg.state);
                    }}
                }} catch (e) {{}}
            }};
        }}

        function updateStatus() {{
            if (ws && ws.readyState === WebSocket.OPEN) {{
                ws.send(JSON.stringify({{ action: 'status' }}));
            }}
            setTimeout(updateStatus, 5000);
        }}

        function updateUI(data) {{
            document.getElementById('current-tier').textContent = data.tier.toUpperCase();
            document.getElementById('stat-model').textContent = data.model || '--';
            document.getElementById('stat-memory').textContent = data.memory_entries;
            document.getElementById('stat-npub').textContent = data.npub || '--';
            document.getElementById('npub-label').textContent = data.npub_label || 'Dumclaw';

            // Show/hide owner label based on whether owner npub is set
            const npubLabel = document.getElementById('npub-label');
            if (data.has_owner) {{
                npubLabel.style.display = 'inline-block';
                document.getElementById('npub-container').title = 'Click to toggle between Dumclaw and your npub';
            }} else {{
                npubLabel.style.display = 'none';
            }}

            // Memory encryption status
            const memStatus = document.getElementById('memory-status');
            if (memStatus) {{
                const encStatus = data.memory_encrypted || 'local';
                if (encStatus === 'bunker') {{
                    memStatus.textContent = '🔒 Bunker';
                    memStatus.className = 'memory-status encrypted';
                }} else if (encStatus === 'local') {{
                    memStatus.textContent = '🔒 Local';
                    memStatus.className = 'memory-status encrypted';
                }} else {{
                    memStatus.textContent = '⚠ Unlocked';
                    memStatus.className = 'memory-status warning';
                }}
            }}

            // Update mode buttons
            document.querySelectorAll('.mode-btn').forEach(btn => {{
                btn.classList.toggle('active', btn.dataset.tier === data.tier);
            }});
        }}

        // Session State
        const SESSION_STYLES = {{
            idle:    {{ dotClass: 'dot-idle',    textClass: 'morph-idle',    label: 'SESSION IDLE' }},
            active:  {{ dotClass: 'dot-active',  textClass: 'morph-active',  label: 'SESSION ACTIVE' }},
            warming: {{ dotClass: 'dot-warming', textClass: 'morph-warming', label: 'LOADING...' }},
            cooling: {{ dotClass: 'dot-cooling', textClass: 'morph-cooling', label: 'UNLOADING...' }},
        }};

        function applySessionState(state) {{
            const style = SESSION_STYLES[state];
            if (!style) return;

            const dot = document.getElementById('session-dot');
            const text = document.getElementById('session-text');

            if (dot) {{
                dot.className = 'session-dot ' + style.dotClass;
            }}
            if (text) {{
                text.className = 'status-text ' + style.textClass;
                text.textContent = style.label;
            }}
        }}

        // Request session state on connect
        if (ws && ws.readyState === WebSocket.OPEN) {{
            ws.send(JSON.stringify({{ action: 'session_state' }}));
        }}

        // Npub Toggle
        let npubView = 'dumclaw';
        document.getElementById('npub-container')?.addEventListener('click', async () => {{
            try {{
                const res = await fetch('/api/npub/toggle', {{ method: 'POST' }});
                const data = await res.json();
                npubView = data.active;
                document.getElementById('npub-label').textContent = data.active === 'owner' ? 'You' : 'Dumclaw';
                document.getElementById('stat-npub').textContent = data.npub;
            }} catch (e) {{
                console.error('Failed to toggle npub:', e);
            }}
        }});

        // Model Selector
        function loadModels() {{
            fetch('/api/models')
                .then(r => r.json())
                .then(data => {{
                    const list = document.getElementById('model-list');
                    const current = document.getElementById('stat-model');

                    if (data.models && data.models.length > 0) {{
                        list.innerHTML = data.models.map(model => `
                            <div class="model-item ${{model === data.current ? 'active' : ''}}" data-model="${{model}}">
                                ${{model}}
                            </div>
                        `).join('');

                        // Add click handlers
                        list.querySelectorAll('.model-item').forEach(item => {{
                            item.addEventListener('click', () => switchModel(item.dataset.model));
                        }});
                    }} else {{
                        list.innerHTML = '<div class="model-item loading">Loading models...</div>';
                    }}
                }});
        }}

        function switchModel(model) {{
            const list = document.getElementById('model-list');
            list.querySelectorAll('.model-item').forEach(item => {{
                item.classList.remove('active');
                if (item.dataset.model === model) {{
                    item.classList.add('loading');
                    item.textContent = 'Switching...';
                }}
            }});

            fetch('/api/models/switch', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ model }})
            }})
            .then(r => r.json())
            .then(data => {{
                if (data.success) {{
                    document.getElementById('stat-model').textContent = model;
                    loadModels(); // Reload to update active state
                }} else {{
                    alert('Failed to switch model: ' + (data.error || 'Unknown error'));
                    loadModels();
                }}
            }});
        }}

        // Toggle model dropdown
        document.addEventListener('DOMContentLoaded', () => {{
            const dropdown = document.getElementById('model-dropdown');
            const list = document.getElementById('model-list');

            dropdown.addEventListener('click', () => {{
                list.classList.toggle('open');
                if (list.classList.contains('open')) {{
                    loadModels();
                }}
            }});

            // Close on outside click
            document.addEventListener('click', (e) => {{
                if (!e.target.closest('.model-selector')) {{
                    list.classList.remove('open');
                }}
            }});
        }});

        function addMessage(role, content) {{
            const conv = document.getElementById('messages');
            const msg = document.createElement('div');
            msg.className = `message ${{role}}`;
            msg.innerHTML = `
                <div class="role">${{role === 'user' ? 'You' : 'Dumclaw'}}</div>
                <div class="content">${{content}}</div>
            `;
            conv.prepend(msg);
            conv.scrollTop = 0;
        }}

        let startupCompleteShown = false;

        function updateStartup(items) {{
            // Only process if there are actual items
            if (!items || items.length === 0) return;

            // Find the running step (current action)
            const runningItem = items.find(item => item.status === 'running');

            if (runningItem) {{
                statusDot.className = 'startup-dot running';
                statusText.textContent = runningItem.name;
            }} else if (!startupCompleteShown) {{
                // Check if startup is complete
                const allDone = items.every(item => item.status === 'done');
                if (allDone) {{
                    startupCompleteShown = true;
                    statusDot.className = 'startup-dot done';
                    statusText.textContent = 'All systems ready';
                    // Return to systems check after delay
                    setTimeout(() => {{
                        statusDot.className = 'startup-dot confirmed';
                        statusText.textContent = 'ALL SYSTEMS CHECK';
                    }}, 5000);
                }}
            }}
        }}

        // System Monitor
        const graphData = {{ ram: [], cpu: [], vram: [] }};
        const maxDataPoints = 30;

        function updateSystemStats() {{
            fetch('/api/system-stats')
                .then(r => r.json())
                .then(data => {{
                    // Update percentages
                    document.getElementById('ram-pct').textContent = data.ram + '%';
                    document.getElementById('cpu-pct').textContent = data.cpu + '%';
                    document.getElementById('sys-time').textContent = data.time;

                    // Update GPU/VRAM visibility and values
                    const vramLegend = document.getElementById('vram-legend');
                    if (data.has_gpu) {{
                        vramLegend.style.display = 'inline-block';
                        document.getElementById('vram-pct').textContent = data.gpu + '%';

                        // Add to graph
                        graphData.vram.push(data.gpu);
                    }} else {{
                        vramLegend.style.display = 'none';
                    }}

                    // Add to graph data
                    graphData.ram.push(data.ram);
                    graphData.cpu.push(data.cpu);

                    // Keep only last N points
                    if (graphData.ram.length > maxDataPoints) {{
                        graphData.ram.shift();
                        graphData.cpu.shift();
                    }}

                    // Draw graph
                    drawGraph();
                }});
        }}

        function drawGraph() {{
            const canvas = document.getElementById('system-graph');
            if (!canvas) return;

            const ctx = canvas.getContext('2d');
            const w = canvas.width;
            const h = canvas.height;

            // Clear
            ctx.fillStyle = '#0a0a0a';
            ctx.fillRect(0, 0, w, h);

            // Draw grid lines
            ctx.strokeStyle = '#1a1a1a';
            ctx.lineWidth = 1;
            for (let i = 0; i <= 4; i++) {{
                const y = (h / 4) * i;
                ctx.beginPath();
                ctx.moveTo(0, y);
                ctx.lineTo(w, y);
                ctx.stroke();
            }}

            // Draw RAM line (green)
            if (graphData.ram.length > 1) {{
                ctx.strokeStyle = '#4a8a42';
                ctx.lineWidth = 2;
                ctx.beginPath();
                for (let i = 0; i < graphData.ram.length; i++) {{
                    const x = (w / maxDataPoints) * i;
                    const y = h - (graphData.ram[i] / 100) * h;
                    if (i === 0) ctx.moveTo(x, y);
                    else ctx.lineTo(x, y);
                }}
                ctx.stroke();
            }}

            // Draw CPU line (orange)
            if (graphData.cpu.length > 1) {{
                ctx.strokeStyle = '#cc5500';
                ctx.lineWidth = 2;
                ctx.beginPath();
                for (let i = 0; i < graphData.cpu.length; i++) {{
                    const x = (w / maxDataPoints) * i;
                    const y = h - (graphData.cpu[i] / 100) * h;
                    if (i === 0) ctx.moveTo(x, y);
                    else ctx.lineTo(x, y);
                }}
                ctx.stroke();
            }}

            // Draw VRAM line (purple) - only if GPU detected
            if (graphData.vram.length > 1) {{
                ctx.strokeStyle = '#9966cc';
                ctx.lineWidth = 2;
                ctx.beginPath();
                for (let i = 0; i < graphData.vram.length; i++) {{
                    const x = (w / maxDataPoints) * i;
                    const y = h - (graphData.vram[i] / 100) * h;
                    if (i === 0) ctx.moveTo(x, y);
                    else ctx.lineTo(x, y);
                }}
                ctx.stroke();
            }}
        }}

        // Event listeners
        document.getElementById('send-btn').addEventListener('click', sendMessage);
        document.getElementById('message-input').addEventListener('keypress', (e) => {{
            if (e.key === 'Enter') sendMessage();
        }});

        // Memory search
        document.getElementById('memory-search-btn').addEventListener('click', searchMemories);
        document.getElementById('memory-search-input').addEventListener('keypress', (e) => {{
            if (e.key === 'Enter') searchMemories();
        }});

        function searchMemories() {{
            const input = document.getElementById('memory-search-input');
            const query = input.value.trim();
            if (!query) return;

            fetch('/api/memory/search?q=' + encodeURIComponent(query))
                .then(r => r.json())
                .then(data => {{
                    const messagesDiv = document.getElementById('messages');

                    // Add search header
                    const header = document.createElement('div');
                    header.className = 'memory-search-header';
                    header.textContent = '🔍 Memory Search: "' + query + '" (' + data.results.length + ' results)';
                    messagesDiv.appendChild(header);

                    // Add results
                    data.results.forEach(result => {{
                        const div = document.createElement('div');
                        div.className = 'memory-result';
                        div.innerHTML = '<div class="memory-result-you">You: ' + escapeHtml(result.user) + '</div>' +
                                       '<div class="memory-result-assistant">Assistant: ' + escapeHtml(result.assistant) + '</div>' +
                                       '<div class="memory-result-time">' + result.timestamp + '</div>';
                        messagesDiv.appendChild(div);
                    }});

                    // Scroll to bottom
                    messagesDiv.scrollTop = messagesDiv.scrollHeight;
                }});
        }}

        function escapeHtml(text) {{
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        }}

        function sendMessage() {{
            const input = document.getElementById('message-input');
            const msg = input.value.trim();
            if (!msg) return;

            addMessage('user', msg);
            input.value = '';

            if (ws && ws.readyState === WebSocket.OPEN) {{
                ws.send(JSON.stringify({{ action: 'message', content: msg }}));
            }} else {{
                fetch('/api/message', {{
                    method: 'POST',
                    headers: {{ 'Content-Type': 'application/json' }},
                    body: JSON.stringify({{ message: msg }})
                }})
                .then(r => r.json())
                .then(data => {{
                    if (data.success) {{
                        addMessage('assistant', data.response.content);
                    }}
                }});
            }}
        }}

        // Tier slider
        document.querySelectorAll('.tier-option').forEach(option => {{
            option.addEventListener('click', () => {{
                const tier = option.dataset.tier;

                // Update active state
                document.querySelectorAll('.tier-option').forEach(o => o.classList.remove('active'));
                option.classList.add('active');

                // Update ambient lighting
                document.body.className = 'tier-' + tier;

                // Update status bar
                document.getElementById('current-tier').textContent = tier.toUpperCase();

                // Send to backend and refresh models
                fetch('/api/tier', {{
                    method: 'POST',
                    headers: {{ 'Content-Type': 'application/json' }},
                    body: JSON.stringify({{ tier }})
                }})
                .then(r => r.json())
                .then(data => {{
                    if (data.success) {{
                        // Update model dropdown with new tier's model
                        if (data.model) {{
                            document.getElementById('stat-model').textContent = data.model;
                        }}
                        // Refresh models list
                        loadModels();
                    }}
                }});
            }});
        }});

        // Initialize tier from backend
        fetch('/api/status')
            .then(r => r.json())
            .then(data => {{
                const tier = data.tier || 'dum';
                document.body.className = 'tier-' + tier;
                document.querySelectorAll('.tier-option').forEach(o => {{
                    o.classList.toggle('active', o.dataset.tier === tier);
                }});
            }});

        // Settings modal
        const modal = document.getElementById('modal-overlay');
        document.getElementById('settings-btn').addEventListener('click', () => {{
            modal.classList.add('active');
            loadSettingsTab('relays');
        }});
        document.getElementById('modal-close').addEventListener('click', () => {{
            modal.classList.remove('active');
        }});
        modal.addEventListener('click', (e) => {{
            if (e.target === modal) modal.classList.remove('active');
        }});

        document.querySelectorAll('.modal-tab').forEach(tab => {{
            tab.addEventListener('click', () => {{
                document.querySelectorAll('.modal-tab').forEach(t => t.classList.remove('active'));
                tab.classList.add('active');
                loadSettingsTab(tab.dataset.tab);
            }});
        }});

        function loadSettingsTab(tab) {{
            const content = document.getElementById('modal-content');
            const tabs = {{
                relays: `
                    <div class="settings-group">
                        <div class="settings-group-title">Active Relays</div>
                        <div id="settings-relay-list">
                            <div style="color: var(--text-dim); padding: 10px 0;">Loading...</div>
                        </div>
                    </div>
                    <div class="settings-group">
                        <div class="settings-group-title">Add Relay</div>
                        <div class="settings-item">
                            <input type="text" id="settings-relay-input" class="settings-input" placeholder="wss://relay.example.com" />
                            <button class="send-btn" style="padding: 8px 15px;" onclick="addRelaySettings()">ADD</button>
                        </div>
                    </div>
                `,
                filters: `
                    <div class="settings-group">
                        <div class="settings-group-title">Event Kinds</div>
                        <div class="settings-item">
                            <span class="settings-label">Kind 1 (Notes)</span>
                            <input type="checkbox" id="filter-kind-1" checked onchange="saveFiltersSettings()" />
                        </div>
                        <div class="settings-item">
                            <span class="settings-label">Kind 4 (Encrypted DMs)</span>
                            <input type="checkbox" id="filter-kind-4" checked onchange="saveFiltersSettings()" />
                        </div>
                        <div class="settings-item">
                            <span class="settings-label">Kind 1059 (Gift Wraps)</span>
                            <input type="checkbox" id="filter-kind-1059" checked onchange="saveFiltersSettings()" />
                        </div>
                    </div>
                `,
                bunker: `
                    <div class="settings-group">
                        <div class="settings-group-title">Signing Mode</div>
                        <div class="settings-item">
                            <span class="settings-label">Current Mode</span>
                            <span class="settings-value" id="signing-mode">Bot Keys</span>
                        </div>
                    </div>
                    <div class="settings-group">
                        <div class="settings-group-title">Bunker Connection</div>
                        <div class="settings-item">
                            <span class="settings-label">Status</span>
                            <span class="settings-value" id="bunker-status">Not Connected</span>
                        </div>
                        <div class="settings-item">
                            <button class="send-btn" id="setup-bunker-btn" onclick="openSetupModal()">Connect Bunker</button>
                        </div>
                    </div>
                `,
                cloud: `
                    <div class="settings-group">
                        <div class="settings-group-title">Custom Endpoint (PRO Tier)</div>
                        <div class="settings-item">
                            <span class="settings-label">Provider</span>
                            <select id="cloud-provider" class="settings-input" style="width: 200px;">
                                <option value="routstr">Routstr</option>
                                <option value="openrouter">OpenRouter</option>
                                <option value="groq">Groq</option>
                                <option value="custom">Custom</option>
                            </select>
                        </div>
                        <div class="settings-item">
                            <span class="settings-label">Endpoint</span>
                            <input type="text" id="cloud-endpoint" class="settings-input" placeholder="https://api.routstr.io" />
                        </div>
                        <div class="settings-item">
                            <span class="settings-label">API Key</span>
                            <input type="password" id="cloud-api-key" class="settings-input" placeholder="sk-..." />
                        </div>
                        <div class="settings-item">
                            <span class="settings-label">Enable Cloud</span>
                            <div class="cron-toggle" id="cloud-enabled-toggle"></div>
                        </div>
                    </div>
                    <div class="settings-group">
                        <div class="settings-item">
                            <button class="send-btn" id="cloud-test-btn" style="padding: 8px 15px;">Test Connection</button>
                            <button class="send-btn" id="cloud-save-btn" style="padding: 8px 15px;">Save</button>
                        </div>
                    </div>
                    <div class="settings-group">
                        <div class="settings-group-title">Ollama Cloud Models</div>
                        <div class="settings-item">
                            <span class="settings-label" style="color: var(--gold);">⚠️ PRO TIER ONLY</span>
                        </div>
                        <div class="settings-item">
                            <span class="settings-label">Show Ollama cloud models</span>
                            <div class="cron-toggle" id="cloud-ollama-toggle"></div>
                        </div>
                        <div class="settings-item">
                            <span class="settings-value" style="color: var(--text-dim); font-size: 0.65rem;">
                                Enable to show Ollama :cloud models in dropdown
                            </span>
                        </div>
                    </div>
                `,
                security: `
                    <div class="settings-group">
                        <div class="settings-group-title">Nostr Identity</div>
                        <div class="settings-item">
                            <span class="settings-label">Dumclaw Npub</span>
                            <span class="settings-value" id="settings-dumclaw-npub" style="font-family: monospace; font-size: 0.75rem;">--</span>
                        </div>
                        <div class="settings-item">
                            <span class="settings-label">Owner Npub</span>
                            <span class="settings-value" id="settings-owner-npub" style="font-family: monospace; font-size: 0.75rem;">Not set</span>
                        </div>
                    </div>
                    <div class="settings-group">
                        <div class="settings-group-title">Allowed Npubs</div>
                        <div id="allowed-npubs-list">
                            <div class="settings-item">
                                <span class="settings-label" style="color: var(--text-dim);">No npubs configured</span>
                            </div>
                        </div>
                    </div>
                    <div class="settings-group">
                        <div class="settings-group-title">Add Npub</div>
                        <div class="settings-item">
                            <input type="text" class="settings-input" id="add-npub-input" placeholder="npub1..." />
                            <button class="send-btn" id="add-npub-btn" style="padding: 8px 15px;">ADD</button>
                        </div>
                    </div>
                `,
                privacy: `
                    <div class="settings-group">
                        <div class="settings-group-title">Privacy Shield</div>
                        <div class="settings-item">
                            <span class="settings-label">Shield Enabled</span>
                            <div class="cron-toggle active" id="privacy-shield-toggle" onclick="this.classList.toggle('active'); savePrivacySettings();"></div>
                        </div>
                        <div class="settings-item">
                            <span class="settings-label">Cloud Escalation</span>
                            <div class="cron-toggle" id="privacy-escalation-toggle" onclick="this.classList.toggle('active'); savePrivacySettings();"></div>
                        </div>
                    </div>
                `,
                skills: `
                    <div class="settings-group">
                        <div class="settings-group-title">Installed Skills</div>
                        <div id="skills-list">
                            <div class="settings-item">
                                <span class="settings-label" style="color: var(--text-dim);">Loading skills...</span>
                            </div>
                        </div>
                    </div>
                `,
                logs: `
                    <div class="settings-group">
                        <div class="settings-group-title">Recent Logs</div>
                        <pre id="logs-container" style="font-size: 0.7rem; color: var(--text-dim); white-space: pre-wrap;">Loading logs...</pre>
                    </div>
                `
            }};
            content.innerHTML = tabs[tab] || '<p>No content</p>';

            // Load security data when security tab is opened
            if (tab === 'security') {{
                loadSecurityData();
            }}
            // Load cloud settings when cloud tab is opened
            if (tab === 'cloud') {{
                loadCloudSettings();
            }}
            // Load filters settings when filters tab is opened
            if (tab === 'filters') {{
                loadFiltersSettings();
            }}
            // Load privacy settings when privacy tab is opened
            if (tab === 'privacy') {{
                loadPrivacySettings();
            }}
            // Load skills list when skills tab is opened
            if (tab === 'skills') {{
                loadSkills();
            }}
            // Load logs when logs tab is opened
            if (tab === 'logs') {{
                loadLogs();
            }}
            // Load bunker status when bunker tab is opened
            if (tab === 'bunker') {{
                loadBunkerStatus();
            }}
            if (tab === 'relays') {{
                loadRelaysSettings();
            }}
        }}

        function loadRelaysSettings() {{
            fetch('/api/relays')
                .then(r => r.json())
                .then(data => {{
                    const container = document.getElementById('settings-relay-list');
                    if (!container) return;
                    if (data.length === 0) {{
                        container.innerHTML = '<div style="color: var(--text-dim); padding: 10px 0;">No relays configured</div>';
                        return;
                    }}
                    container.innerHTML = data.map(relay => `
                        <div class="settings-item">
                            <span class="settings-label">${{relay.url}}</span>
                            <div class="knob-control">
                                <div class="relay-indicator ${{relay.connected ? 'connected' : relay.error ? 'error' : ''}}"></div>
                                <span class="settings-value">${{relay.connected ? 'Connected' : relay.error ? relay.error : 'Offline'}}</span>
                                <button class="send-btn" style="padding: 4px 8px; margin-left: 8px;" onclick="removeRelaySettings('${{relay.url}}')">×</button>
                            </div>
                        </div>
                    `).join('');
                }})
                .catch(() => {{
                    const container = document.getElementById('settings-relay-list');
                    if (container) container.innerHTML = '<div style="color: var(--red); padding: 10px 0;">Failed to load relays</div>';
                }});
        }}

        function addRelaySettings() {{
            const input = document.getElementById('settings-relay-input');
            if (!input) return;
            const url = input.value.trim();
            if (!url) return;

            fetch('/api/relays', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ url }})
            }})
            .then(r => r.json())
            .then(data => {{
                if (data.success) {{
                    input.value = '';
                    loadRelaysSettings();
                    updateRelays();
                }} else {{
                    alert('Failed to add relay: ' + (data.error || 'Unknown error'));
                }}
            }})
            .catch(err => alert('Failed to add relay: ' + err));
        }}

        function removeRelaySettings(url) {{
            if (!confirm('Remove ' + url + '?')) return;
            fetch('/api/relays?url=' + encodeURIComponent(url), {{
                method: 'DELETE'
            }})
            .then(r => r.json())
            .then(data => {{
                if (data.success) {{
                    loadRelaysSettings();
                    updateRelays();
                }} else {{
                    alert('Failed to remove relay: ' + (data.error || 'Unknown error'));
                }}
            }})
            .catch(err => alert('Failed to remove relay: ' + err));
        }}

        function loadBunkerStatus() {{
            fetch('/api/setup/status')
                .then(r => r.json())
                .then(data => {{
                    const statusEl = document.getElementById('bunker-status');
                    const btn = document.getElementById('setup-bunker-btn');
                    if (statusEl) {{
                        if (data.status === 'connected') {{
                            statusEl.textContent = 'Connected';
                            statusEl.style.color = 'var(--green)';
                            if (btn) {{
                                btn.textContent = 'Reconnect';
                            }}
                        }} else {{
                            statusEl.textContent = 'Not Connected';
                            statusEl.style.color = 'var(--text-dim)';
                            if (btn) {{
                                btn.textContent = 'Connect Bunker';
                            }}
                        }}
                    }}
                }});
        }}

        // Cloud tab functions
        function loadCloudSettings() {{
            fetch('/api/cloud/settings')
                .then(r => r.json())
                .then(data => {{
                    document.getElementById('cloud-provider').value = data.provider || 'routstr';
                    document.getElementById('cloud-endpoint').value = data.endpoint || '';
                    document.getElementById('cloud-api-key').value = '';

                    const enabledToggle = document.getElementById('cloud-enabled-toggle');
                    enabledToggle.classList.toggle('active', data.enabled);

                    const ollamaToggle = document.getElementById('cloud-ollama-toggle');
                    ollamaToggle.classList.toggle('active', data.show_ollama_cloud);
                }});
        }}

        // Filters tab functions
        function loadFiltersSettings() {{
            fetch('/api/filters/settings')
                .then(r => r.json())
                .then(data => {{
                    document.getElementById('filter-kind-1').checked = data.kind_1 !== false;
                    document.getElementById('filter-kind-4').checked = data.kind_4 !== false;
                    document.getElementById('filter-kind-1059').checked = data.kind_1059 !== false;
                }});
        }}

        function saveFiltersSettings() {{
            const data = {{
                kind_1: document.getElementById('filter-kind-1').checked,
                kind_4: document.getElementById('filter-kind-4').checked,
                kind_1059: document.getElementById('filter-kind-1059').checked,
            }};
            fetch('/api/filters/settings', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify(data)
            }}).then(r => r.json()).then(d => {{
                if (d.success) console.log('Filters saved');
            }});
        }}

        // Privacy tab functions
        function loadPrivacySettings() {{
            fetch('/api/privacy/settings')
                .then(r => r.json())
                .then(data => {{
                    document.getElementById('privacy-shield-toggle').classList.toggle('active', data.shield_enabled);
                    document.getElementById('privacy-escalation-toggle').classList.toggle('active', data.cloud_escalation);
                }});
        }}

        function savePrivacySettings() {{
            const data = {{
                shield_enabled: document.getElementById('privacy-shield-toggle').classList.contains('active'),
                cloud_escalation: document.getElementById('privacy-escalation-toggle').classList.contains('active'),
            }};
            fetch('/api/privacy/settings', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify(data)
            }}).then(r => r.json()).then(d => {{
                if (d.success) console.log('Privacy settings saved');
            }});
        }}

        // Skills tab functions
        function loadSkills() {{
            fetch('/api/skills/list')
                .then(r => r.json())
                .then(data => {{
                    const container = document.getElementById('skills-list');
                    if (container && data.skills) {{
                        container.innerHTML = data.skills.map(skill => `
                            <div class="settings-item">
                                <div>
                                    <div class="settings-label">${{skill.name}}</div>
                                    <div style="font-size: 0.65rem; color: var(--text-dim);">${{skill.description}}</div>
                                </div>
                                <div class="cron-toggle ${{skill.enabled ? 'active' : ''}}" data-skill="${{skill.name}}"></div>
                            </div>
                        `).join('');
                    }}
                }});
        }}

        // Logs tab functions
        function loadLogs() {{
            fetch('/api/logs')
                .then(r => r.json())
                .then(data => {{
                    const container = document.getElementById('logs-container');
                    if (container && data.logs) {{
                        if (data.logs.length === 0) {{
                            container.textContent = 'No logs yet';
                        }} else {{
                            const logLines = data.logs.map(log => {{
                                const level = log.level || 'INFO';
                                let color = 'var(--text-dim)';
                                if (level === 'ERROR') color = 'var(--red)';
                                else if (level === 'WARN') color = 'var(--orange)';
                                else if (level === 'INFO') color = 'var(--text-secondary)';
                                return `<span style="color: ${{color}}">[${{log.timestamp}}] ${{level}}: ${{log.message}}</span>`;
                            }});
                            container.innerHTML = logLines.join('\\n');
                        }}
                    }}
                }})
                .catch(() => {{
                    const container = document.getElementById('logs-container');
                    if (container) {{
                        container.textContent = 'Failed to load logs';
                    }}
                }});
        }}

        // Cloud toggle handlers
        document.addEventListener('click', (e) => {{
            if (e.target.id === 'cloud-enabled-toggle' || e.target.closest('#cloud-enabled-toggle')) {{
                const toggle = document.getElementById('cloud-enabled-toggle');
                toggle.classList.toggle('active');
            }}
            if (e.target.id === 'cloud-ollama-toggle' || e.target.closest('#cloud-ollama-toggle')) {{
                const toggle = document.getElementById('cloud-ollama-toggle');
                toggle.classList.toggle('active');
            }}
            if (e.target.id === 'cloud-test-btn' || e.target.closest('#cloud-test-btn')) {{
                testCloudConnection();
            }}
            if (e.target.id === 'cloud-save-btn' || e.target.closest('#cloud-save-btn')) {{
                saveCloudSettings();
            }}
        }});

        function testCloudConnection() {{
            fetch('/api/cloud/test')
                .then(r => r.json())
                .then(data => {{
                    if (data.success) {{
                        alert('Connection successful! Models: ' + (data.models?.length || 0));
                    }} else {{
                        alert('Connection failed: ' + data.error);
                    }}
                }});
        }}

        function saveCloudSettings() {{
            const provider = document.getElementById('cloud-provider').value;
            const endpoint = document.getElementById('cloud-endpoint').value;
            const apiKey = document.getElementById('cloud-api-key').value;
            const enabled = document.getElementById('cloud-enabled-toggle').classList.contains('active');
            const showOllamaCloud = document.getElementById('cloud-ollama-toggle').classList.contains('active');

            fetch('/api/cloud/settings', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{
                    provider,
                    endpoint,
                    api_key: apiKey,
                    enabled,
                    show_ollama_cloud: showOllamaCloud
                }})
            }})
            .then(r => r.json())
            .then(data => {{
                if (data.success) {{
                    alert('Cloud settings saved!');
                }} else {{
                    alert('Failed to save: ' + (data.error || 'Unknown error'));
                }}
            }});
        }}

        // Security tab functions
        function loadSecurityData() {{
            fetch('/api/npubs')
                .then(r => r.json())
                .then(data => {{
                    // Update Dumclaw npub
                    const dumclawEl = document.getElementById('settings-dumclaw-npub');
                    if (dumclawEl && data.dumclaw_npub) {{
                        dumclawEl.textContent = data.dumclaw_npub.slice(0, 16) + '...';
                    }}

                    // Update owner npub
                    const ownerEl = document.getElementById('settings-owner-npub');
                    if (ownerEl) {{
                        if (data.owner_npub) {{
                            ownerEl.textContent = data.owner_npub.slice(0, 16) + '...';
                        }} else {{
                            ownerEl.textContent = 'Not set';
                            ownerEl.style.color = 'var(--text-dim)';
                        }}
                    }}

                    // Render allowed npubs list
                    const listEl = document.getElementById('allowed-npubs-list');
                    if (listEl && data.allowed_npubs && data.allowed_npubs.length > 0) {{
                        listEl.innerHTML = data.allowed_npubs.map(npub => `
                            <div class="settings-item">
                                <span class="settings-label" style="font-family: monospace; font-size: 0.75rem;">${{npub.slice(0, 16)}}...</span>
                                <button class="send-btn" style="padding: 4px 10px; font-size: 0.7rem;" onclick="removeNpub('${{npub}}')">REMOVE</button>
                            </div>
                        `).join('');
                    }}
                }});
        }}

        function removeNpub(npub) {{
            // TODO: Implement remove npub API
            console.log('Remove npub:', npub);
        }}

        // Add npub button handler
        document.addEventListener('click', (e) => {{
            if (e.target.id === 'add-npub-btn' || e.target.closest('#add-npub-btn')) {{
                const input = document.getElementById('add-npub-input');
                if (input && input.value) {{
                    console.log('Add npub:', input.value);
                    input.value = '';
                }}
            }}
        }});

        // Cron jobs rendering
        function renderCronJobs(jobs) {{
            const list = document.getElementById('cron-list');
            list.innerHTML = jobs.map(job => `
                <div class="cron-item">
                    <div class="cron-item-info">
                        <span class="cron-item-name">${{job.name}}</span>
                        <span class="cron-item-schedule">${{job.schedule}} → ${{job.skill}}</span>
                    </div>
                    <div class="cron-item-status">
                        <span class="cron-badge ${{job.status}}">${{job.status}}</span>
                        <div class="cron-toggle ${{job.enabled ? 'active' : ''}}" onclick="this.classList.toggle('active')"></div>
                    </div>
                </div>
            `).join('');
        }}

        // Load initial data
        fetch('/api/startup')
            .then(r => r.json())
            .then(data => updateStartup(data.items));

        fetch('/api/cron-jobs')
            .then(r => r.json())
            .then(data => renderCronJobs(data));

        fetch('/api/relays')
            .then(r => r.json())
            .then(data => {{
                const relayList = document.getElementById('relay-list');
                const relayEmpty = document.getElementById('relay-empty');
                const headerCount = document.getElementById('relay-header-count');
                const connected = data.filter(r => r.connected).length;
                const problems = data.filter(r => !r.connected);

                if (headerCount) headerCount.textContent = '[' + connected + ']';

                if (problems.length > 0) {{
                    relayEmpty.style.display = 'none';
                    relayList.innerHTML = problems.map(relay => `
                        <div class="relay-item">
                            <div class="relay-indicator error"></div>
                            <div class="relay-info">
                                <div class="relay-url">${{formatRelayName(relay.url)}}</div>
                            </div>
                        </div>
                    `).join('');
                }} else {{
                    relayEmpty.style.display = 'flex';
                    relayEmpty.querySelector('.relay-indicator').className = 'relay-indicator connected';
                    relayEmpty.querySelector('.relay-url').textContent = 'OK';
                }}
            }});

        // Update relay status periodically
        function updateRelays() {{
            const relayList = document.getElementById('relay-list');
            const relayEmpty = document.getElementById('relay-empty');
            const headerCount = document.getElementById('relay-header-count');

            if (!relayList || !relayEmpty) return;

            fetch('/api/relays')
                .then(r => r.json())
                .then(data => {{
                    const problems = data.filter(r => !r.connected);
                    const connected = data.filter(r => r.connected).length;

                    // Header shows connected count
                    if (headerCount) headerCount.textContent = '[' + connected + ']';

                    // Show only problem relays, no details
                    if (problems.length > 0) {{
                        relayEmpty.style.display = 'none';
                        relayList.innerHTML = problems.map(relay => `
                            <div class="relay-item">
                                <div class="relay-indicator error"></div>
                                <div class="relay-info">
                                    <div class="relay-url">${{formatRelayName(relay.url)}}</div>
                                </div>
                            </div>
                        `).join('');
                    }} else {{
                        relayEmpty.style.display = 'flex';
                        relayEmpty.querySelector('.relay-indicator').className = 'relay-indicator connected';
                        relayEmpty.querySelector('.relay-url').textContent = 'OK';
                    }}
                }})
                .catch(err => {{}});
        }}

        // Wait for DOM to be ready, then start periodic updates
        function initRelayUpdates() {{
            if (document.getElementById('relay-list')) {{
                console.log('[Relay UI] DOM ready, starting relay updates');
                updateRelays();
                setInterval(updateRelays, 5000);
            }} else {{
                setTimeout(initRelayUpdates, 100);
            }}
        }}
        setTimeout(initRelayUpdates, 500);

        // Start WebSocket
        connect();

        // Setup Flow
        const setupOverlay = document.getElementById('setup-overlay');
        const setupContent = document.getElementById('setup-content');
        const setupCloseBtn = document.getElementById('setup-close');
        let setupBunkerBtn = null;

        function hideSetupModal() {{
            setupOverlay.classList.remove('active');
        }}

        function openSetupModal() {{
            setupBunkerBtn = document.getElementById('setup-bunker-btn');
            setupOverlay.classList.add('active');
            startSetup();
        }}

        setupCloseBtn.addEventListener('click', hideSetupModal);
        setupOverlay.addEventListener('click', (e) => {{
            if (e.target === setupOverlay) hideSetupModal();
        }});

        async function startSetup() {{
            // Step 1: Get QR code
            document.getElementById('setup-step-1').style.display = 'block';
            document.getElementById('setup-step-2').style.display = 'none';
            document.getElementById('setup-step-3').style.display = 'none';

            try {{
                // Fetch QR code as image
                const qrContainer = document.getElementById('qr-container');
                qrContainer.innerHTML = '<img id="setup-qr-image" style="max-width: 300px; border: 10px solid white;" />';

                const img = document.getElementById('setup-qr-image');
                img.src = '/api/setup/qr.png?' + Date.now();

                img.onload = () => {{
                    // QR loaded successfully, start waiting
                    waitForBunker();
                }};

                img.onerror = () => {{
                    qrContainer.innerHTML = '<div style="color: var(--red); padding: 20px;">Failed to load QR code. Make sure qrcode[pil] is installed.</div>';
                }};

            }} catch (e) {{
                document.getElementById('qr-container').innerHTML =
                    '<div style="color: var(--red);">Failed to generate QR: ' + e.message + '</div>';
            }}
        }}

        async function waitForBunker() {{
            document.getElementById('setup-step-1').style.display = 'none';
            document.getElementById('setup-step-2').style.display = 'block';

            const statusIcon = document.querySelector('.setup-step-2 .status-icon') ||
                document.getElementById('setup-step-2').querySelector('.status-icon');

            let attempts = 0;
            const maxAttempts = 30;

            while (attempts < maxAttempts) {{
                try {{
                    const response = await fetch('/api/setup/wait', {{ method: 'POST' }});
                    const data = await response.json();

                    if (data.success) {{
                        document.getElementById('setup-step-2').style.display = 'none';
                        document.getElementById('setup-step-3').style.display = 'block';

                        // Complete setup
                        await completeBunkerSetup();
                        return;
                    }}
                }} catch (e) {{
                    console.error('Wait error:', e);
                }}

                attempts++;
                await new Promise(r => setTimeout(r, 2000));
            }}

            // Timeout
            document.getElementById('setup-step-2').querySelector('.setup-status').innerHTML =
                '<div class="status-icon" style="font-size: 3rem; margin-bottom: 20px;">⏰</div>' +
                '<p style="color: var(--red); margin-bottom: 10px;">Timeout</p>' +
                '<p style="color: var(--text-dim); font-size: 0.8rem;">Please try again.</p>';
        }}

        async function completeBunkerSetup() {{
            try {{
                const response = await fetch('/api/setup/complete', {{ method: 'POST' }});
                const data = await response.json();

                if (data.success) {{
                    setupBunkerBtn.textContent = 'Bunker Connected';
                    setupBunkerBtn.classList.add('connected');

                    // Update memory status in UI
                    updateStatus();

                    // Close modal after delay
                    setTimeout(hideSetupModal, 2000);
                }}
            }} catch (e) {{
                console.error('Complete error:', e);
            }}
        }}

        // Check existing setup status on load
        async function checkSetupStatus() {{
            try {{
                const response = await fetch('/api/setup/status');
                const data = await response.json();

                if (data.status === 'connected') {{
                    setupBunkerBtn.textContent = 'Bunker Connected';
                    setupBunkerBtn.classList.add('connected');
                }}
            }} catch (e) {{}}
        }}

        checkSetupStatus();

        // Start System Monitor
        updateSystemStats();
        setInterval(updateSystemStats, 2000);

        // Uptime counter
        let startTime = Date.now();
        setInterval(() => {{
            const elapsed = Math.floor((Date.now() - startTime) / 1000);
            const hours = Math.floor(elapsed / 3600);
            const minutes = Math.floor((elapsed % 3600) / 60);
            const seconds = elapsed % 60;
            uptimeEl.textContent = `UP: ${{hours}}h ${{minutes}}m ${{seconds}}s`;
        }}, 1000);
    </script>
</body>
</html>"""

    def set_agent(self, agent):
        """Set the Dumclaw agent instance."""
        self.agent = agent

    def run(self):
        """Run the web server."""

        from dumclaw.network.client_relay import start_client_relay, stop_client_relay

        # Start relay manager as background task
        async def start_relays():
            try:
                print("[Relay] Starting relay manager...")
                self._relay_manager = await start_client_relay()
                if self._relay_manager:
                    self._relay_manager.add_handler(self._on_relay_event)
                    self.log("INFO", "Relay manager started - listening for events")
                    # Update self.relays to match what relay manager is using
                    for url in list(self._relay_manager.relays):
                        if url not in self.relays:
                            self.relays[url] = RelayStatus(url)
                    # Wait for connections to establish
                    await asyncio.sleep(2)
                    # Mark Nostr as ready (at least one relay connected)
                    any_connected = False
                    for url, conn in self._relay_manager.get_status().items():
                        if conn.get("connected"):
                            any_connected = True
                            self.relays[url].connected = True
                            self.log("INFO", f"Relay connected: {url}")
                        else:
                            self.relays[url].connected = False
                            self.log(
                                "WARN", f"Relay failed: {url} - {conn.get('error', 'unknown')}"
                            )
                    if any_connected:
                        self.update_startup_item("Checking Nostr", "done")
                        self.add_startup_item("Ollama listening", "running")
                        # Check Ollama connectivity
                        await self._check_ollama_and_complete()
                    else:
                        self.log("WARN", "No relays connected - Nostr unavailable")
                else:
                    self.log("ERROR", "Relay manager failed to start")
            except Exception as e:
                self.log("ERROR", f"Relay startup failed: {e}")
                import traceback

                traceback.print_exc()

        # Create event loop and start relays before uvicorn
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        # Run relay startup in the event loop before starting uvicorn
        loop.run_until_complete(start_relays())

        # Run uvicorn (this blocks)
        try:
            self.log("INFO", f"Web UI starting on {self.host}:{self.port}")
            uvicorn.run(self.app, host=self.host, port=self.port, log_level="info")
        finally:
            # Cleanup
            loop.run_until_complete(stop_client_relay())
            self.log("INFO", "Web UI stopped")

    async def broadcast(self, message: dict):
        """Broadcast message to all WebSocket clients."""
        for ws in self.websockets:
            try:
                await ws.send_json(message)
            except Exception:
                pass


def start_web(host: str = "localhost", port: int = 8080, agent=None):
    """Start the web UI server."""
    web = DumclawWeb(host=host, port=port)
    if agent:
        web.set_agent(agent)
    web.run()


if __name__ == "__main__":
    start_web()
