Existing Status Text System
Current HTML:
<span class="startup-dot listening" id="status-dot"></span>
<span id="status-text">LISTENING</span>
Current CSS classes for dot:
- .listening - gold pulse animation
- .done - green solid
- .confirmed - green solid, no animation  
- .error - red solid
Current status text values:
- LISTENING - WebSocket connected
- OFFLINE - WebSocket disconnected
- ERROR - WebSocket error
- All systems ready - Startup complete
---
Proposed Morphing Text Schema
CSS Classes for Dot
Class	Color	Animation
.idle	dim gold	none
.active	green	glow pulse
.warming	gold	fast pulse
.cooling	dim	slow fade
.listening	gold	pulse
CSS Classes for Text
Class	Effect
.morph-active	green text, subtle glow
.morph-idle	dim text
.morph-warming	gold text, blink
.morph-cooling	dim text, fade
JavaScript Schema
// WebSocket message format for session state
{
  "action": "session",
  "state": "active" | "idle" | "warming" | "cooling",
  "message": "Optional status message"
}
// State transition classes
const SESSION_STYLES = {
  active:  { dot: "active", text: "morph-active",  label: "SESSION ACTIVE" },
  idle:    { dot: "idle",   text: "morph-idle",    label: "SESSION IDLE" },
  warming: { dot: "warming",text: "morph-warming", label: "LOADING..." },
  cooling: { dot: "cooling",text: "morph-cooling", label: "UNLOADING..." },
};
---
CSS to Add
/* Session morphing states */
.status-text.morph-active {
    color: var(--green);
    text-shadow: 0 0 8px rgba(74, 138, 66, 0.5);
}
.status-text.morph-idle {
    color: var(--text-dim);
}
.status-text.morph-warming {
    color: var(--gold);
    animation: morph-blink 0.8s ease-in-out infinite;
}
.status-text.morph-cooling {
    color: var(--text-dim);
    animation: morph-fade 1.5s ease-in-out infinite;
}
.startup-dot.active {
    background: var(--green);
    box-shadow: 0 0 10px var(--green-glow);
    animation: pulse-dot 1.5s ease-in-out infinite;
}
.startup-dot.idle {
    background: var(--gold);
    opacity: 0.5;
}
.startup-dot.warming {
    background: var(--gold);
    animation: pulse-dot 0.5s ease-in-out infinite;
}
.startup-dot.cooling {
    background: var(--text-dim);
    opacity: 0.5;
    animation: pulse-dot 2s ease-in-out infinite;
}
@keyframes morph-blink {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.5; }
}
@keyframes morph-fade {
    0%, 100% { opacity: 0.3; }
    50% { opacity: 0.6; }
}


**[Relay UI] DOM ready, starting relay updates
[Relay UI] Got relay data: [...]
[Relay Backend] Returning status from relay_manager: {...}**