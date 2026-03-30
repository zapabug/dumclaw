# Session Management & Morphing Text - Implementation Plan

## Overview

Implement on-demand session management for Dumclaw:
- Model loaded on first DM, unloaded after idle timeout
- Status bar morphing text shows session state (no timer)
- WebSocket-driven UI updates

---

## Phase 1: Config & Schema

### 1.1 Config Options
**File:** `src/dumclaw/config/__init__.py`

```python
"session": {
    "mode": "on_demand",           # "always_on" | "on_demand"
    "idle_timeout_seconds": 300,    # 5 min default (3-10 configurable)
    "keep_warm_seconds": 60,        # Grace period before full unload
},
```

### 1.2 Morphing Text CSS Schema
**File:** `src/dumclaw/ui/web.py` (CSS section)

#### Dot Classes
| Class | Color | Animation | State |
|-------|-------|----------|-------|
| `.session-dot` | (base) | - | Container for session dot |
| `.dot-idle` | dim gold | none | Session idle, model loaded |
| `.dot-active` | green | glow pulse | Session active |
| `.dot-warming` | gold | fast pulse | Loading model |
| `.dot-cooling` | dim | slow fade | Unloading model |

#### Text Classes
| Class | Effect | State |
|-------|--------|-------|
| `.morph-idle` | dim text | Session idle |
| `.morph-active` | green text, glow | Session active |
| `.morph-warming` | gold text, blink | Loading model |
| `.morph-cooling` | dim text, fade | Unloading model |

### 1.3 Status Bar Update
**File:** `src/dumclaw/ui/web.py` (HTML section)

```html
<div class="status-bar">
    <div class="status-item">
        <span class="session-dot" id="session-dot"></span>
        <span class="status-text" id="session-text">SESSION IDLE</span>
    </div>
    <div class="status-item">
        <span>TIER: <span id="current-tier">DUM</span></span>
    </div>
    <div class="status-item">
        <span id="uptime">UP: 0h 0m 0s</span>
    </div>
</div>
```

---

## Phase 2: Session Manager

### 2.1 SessionManager Class
**NEW File:** `src/dumclaw/runtime/session.py`

```python
class SessionState(Enum):
    IDLE = "idle"
    WARMING = "warming"
    ACTIVE = "active"
    COOLING = "cooling"

class SessionManager:
    def __init__(self, config: Config):
        self.state = SessionState.IDLE
        self._idle_timer: asyncio.Task | None = None
        self._llm_client: OllamaClient | None = None
        self._last_activity: float = 0
    
    async def start_session(self) -> bool:
        """Load model, transition to ACTIVE."""
    
    async def end_session(self) -> bool:
        """Unload model, transition to IDLE."""
    
    async def ping(self):
        """Reset idle timer on activity."""
    
    def get_state(self) -> SessionState:
        """Return current state."""
    
    def get_websocket_update(self) -> dict:
        """Return WS message payload for state change."""
```

### 2.2 State Machine

```
IDLE ──(incoming DM)──> WARMING ──(model loaded)──> ACTIVE
   ^                                           │
   │                                           │
   └────────(idle timeout)─────────── COOLING ─┘
```

### 2.3 Ollama Model Loading/Unloading

```python
async def _load_model(self, model: str):
    """Load model via Ollama API."""
    # Option: Direct HTTP to Ollama
    # POST /api/generate (triggers load)
    
async def _unload_model(self, model: str):
    """Unload model from memory."""
    # Option A: subprocess.run(['ollama', 'stop', model])
    # Option B: Kill ollama process
    # Option C: Let it idle (simplest for now)
```

---

## Phase 3: Web UI Integration

### 3.1 API Endpoints
**File:** `src/dumclaw/ui/web.py`

```python
@app.get("/api/session")
async def get_session():
    """Get current session state."""
    return JSONResponse({
        "state": session_manager.get_state().value,
    })

@app.post("/api/session/start")
async def start_session():
    """Manually start session."""
    await session_manager.start_session()
    return {"success": True}

@app.post("/api/session/stop")
async def stop_session():
    """Manually end session."""
    await session_manager.end_session()
    return {"success": True}
```

### 3.2 WebSocket Handler

```python
# In _handle_ws_message:
elif action == "session":
    update_session_ui(msg)
elif action == "session_state":
    # Server pushes state change
    apply_session_state(msg.state)
```

### 3.3 JavaScript Session UI

```javascript
const SESSION_STYLES = {
    idle:    { dotClass: "dot-idle",    textClass: "morph-idle",    label: "SESSION IDLE" },
    active:  { dotClass: "dot-active",  textClass: "morph-active",  label: "SESSION ACTIVE" },
    warming: { dotClass: "dot-warming", textClass: "morph-warming", label: "LOADING..." },
    cooling: { dotClass: "dot-cooling", textClass: "morph-cooling", label: "UNLOADING..." },
};

function applySessionState(state) {
    const style = SESSION_STYLES[state];
    const dot = document.getElementById('session-dot');
    const text = document.getElementById('session-text');
    
    // Remove old classes
    dot.className = 'session-dot';
    text.className = 'status-text';
    
    // Apply new classes
    dot.classList.add(style.dotClass);
    text.classList.add(style.textClass);
    text.textContent = style.label;
}
```

---

## Phase 4: CLI Commands

### 4.1 CLI Subcommand
**File:** `src/dumclaw/main.py`

```bash
dumclaw session status    # Show current state (idle/active/warming/cooling)
dumclaw session start     # Manually start session
dumclaw session stop      # Manually end session
dumclaw session mode      # Show/set mode (always_on/on_demand)
```

---

## Phase 5: Documentation

### 5.1 Update Layout Docs
**File:** `docs/dumwebLayout.md`

Add to API Endpoints:
```markdown
GET  /api/session           → Current session state
POST /api/session/start     → Manually start session
POST /api/session/stop      → Manually end session
```

Add to Status Bar:
```markdown
SESSION IDLE|ACTIVE|LOADING|UNLOADING  (morphing text, WebSocket-driven)
```

### 5.2 Update Planning Docs
**File:** `docs/planning.md`

Add to Current Reality Check:
```markdown
| Session Management | In Progress | On-demand with morphing text |
```

---

## Implementation Order

1. **Phase 1:** Config + CSS schema (foundation)
2. **Phase 2:** SessionManager class (core logic)
3. **Phase 3:** Web UI integration (API + JS)
4. **Phase 4:** CLI commands
5. **Phase 5:** Documentation

---

## Testing Checklist

- [ ] `dumclaw session status` shows current state
- [ ] Session starts on first chat message
- [ ] Session ends after idle timeout
- [ ] Status bar morphing text updates on state change
- [ ] Manual `dumclaw session start/stop` works
- [ ] Config option `session.idle_timeout_seconds` respected
- [ ] VRAM freed when session ends

---

## Files to Create/Modify

| File | Action |
|------|--------|
| `src/dumclaw/config/__init__.py` | Add `session` config |
| `src/dumclaw/runtime/session.py` | **NEW** - SessionManager |
| `src/dumclaw/runtime/agent.py` | Integrate SessionManager |
| `src/dumclaw/ui/web.py` | CSS, HTML, API, JS |
| `src/dumclaw/main.py` | CLI subcommands |
| `docs/dumwebLayout.md` | Document changes |
| `docs/planning.md` | Update status |
