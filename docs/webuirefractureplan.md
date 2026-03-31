Dumclaw Web UI Refactor Plan
Goals
1. Vue 3 SPA frontend with TypeScript
2. Keep retro-futuristic control center design
3. Industry-standard architecture
4. Fix bugs after refactor is tested
---
Phase 1: Frontend Project Setup
1.1 Initialize Vue 3 + Vite + TypeScript
frontend/
├── src/
│   ├── main.ts
│   ├── App.vue
│   ├── api/           # API client modules
│   ├── components/     # Reusable Vue components
│   ├── views/         # Page-level components
│   ├── stores/        # Pinia state management
│   ├── composables/   # Vue composables
│   ├── types/         # TypeScript interfaces
│   └── assets/        # CSS, images
├── public/
├── index.html
├── package.json
├── tsconfig.json
├── vite.config.ts
└── .env
1.2 Dependencies
- Vue 3 (composition API)
- Vite (build tool)
- TypeScript
- Pinia (state management)
- Vue Router (SPA routing)
- Axios (HTTP client)
- WebSocket (native)
---
Phase 2: API Design (Backend)
2.1 REST Endpoints (existing → refine)
Endpoint	Method	Purpose
/api/status	GET	System status
/api/relays	GET/POST/DELETE	Relay management
/api/message	POST	Send message
/api/dm	POST	Send DM
/api/memory/search	GET	Search memories
/api/setup/qr	GET	QR code data
/api/tier	GET/POST	Tier management
/api/models	GET	List models
/api/cloud/*	GET/POST	Cloud settings
/api/security/*	POST	Npub management
2.2 WebSocket Endpoint
Endpoint	Purpose
/ws	Real-time updates (events, logs, startup)
2.3 API Response Types (TypeScript)
// src/types/api.ts
interface ApiResponse<T> {
  success: boolean;
  data?: T;
  error?: string;
}
interface SystemStatus {
  name: string;
  tier: 'dum' | 'agent' | 'pro';
  model: string;
  npub: string;
  signing_mode: string;
  uptime: string;
  memory_entries: number;
}
interface RelayStatus {
  url: string;
  connected: boolean;
  latency_ms?: number;
  last_check?: string;
}
---
Phase 3: Frontend Architecture
3.1 State Management (Pinia Stores)
Store	Responsibility
useSystemStore	Status, model, tier, relays
useConversationStore	Chat messages, history
useSetupStore	QR setup flow, bunker status
useMemoryStore	Memory search results
useSettingsStore	Cloud, privacy, filters
3.2 API Client Module
// src/api/client.ts
import axios from 'axios';
const api = axios.create({
  baseURL: '/api',
  timeout: 30000,
});
export default api;
// src/api/endpoints.ts
export const status = () => api.get<SystemStatus>('/status');
export const sendMessage = (msg: string) => api.post('/message', { message: msg });
export const sendDM = (recipient: string, msg: string) => api.post('/dm', { recipient, message: msg });
3.3 WebSocket Composable
// src/composables/useWebSocket.ts
export function useWebSocket() {
  const ws = ref<WebSocket | null>(null);
  const connected = ref(false);
  
  function connect() { /* ... */ }
  function onMessage(handler: (data: any) => void) { /* ... */ }
  
  return { ws, connected, connect, onMessage };
}
---
Phase 4: UI Components
4.1 Component Structure
src/components/
├── control-center/     # Main layout components
│   ├── Header.vue
│   ├── StatusPanel.vue
│   ├── TierSelector.vue
│   └── ModelSelector.vue
├── chat/               # Chat components
│   ├── ChatWindow.vue
│   ├── MessageBubble.vue
│   └── ChatInput.vue
├── relays/             # Relay management
│   ├── RelayList.vue
│   └── RelayItem.vue
├── setup/              # QR setup flow
│   ├── SetupWizard.vue
│   ├── QRDisplay.vue
│   └── SetupStatus.vue
├── memory/             # Memory search
│   ├── MemorySearch.vue
│   └── MemoryResult.vue
└── shared/             # Shared components
    ├── Button.vue
    ├── Modal.vue
    ├── Toggle.vue
    └── LogViewer.vue
4.2 Key Components
ControlCenter.vue (main layout)
- Header with tier selector
- Left panel: System status, relays, memory
- Center: Chat window
- Right panel: Settings, logs
ChatWindow.vue
- Message history
- Real-time updates via WebSocket
- Tool call results display
SetupWizard.vue
- Step 1: Generate QR
- Step 2: Wait for Amber
- Step 3: Complete
---
Phase 5: CSS/Styling
5.1 Keep Retro-Futuristic Theme
/* src/assets/main.css */
:root {
  --bg-dark: #0a0a0a;
  --bg-panel: #111111;
  --border: #2a2a2a;
  --text-primary: #e0e0e0;
  --green: #2d5a27;
  --orange: #cc5500;
  --red: #8b0000;
  --gold: #b8860b;
}
5.2 File Structure
src/assets/
├── main.css        # Global styles, variables
├── fonts.css       # Google Fonts imports
└── components/      # Component-specific styles
    ├── control-center.css
    ├── chat.css
    └── retro-effects.css
---
Phase 6: Migration Steps
6.1 Backend Changes
1. Remove embedded HTML from web.py
2. Add static file serving for Vue build
3. Keep all REST API endpoints
4. Refactor get_status() to return correct format
6.2 Frontend Build & Serve
# Development
cd frontend && npm run dev
# Production
npm run build  # outputs to frontend/dist/
6.3 Backend Static Config
# web.py additions
from fastapi.staticfiles import StaticFiles
app.mount("/static", StaticFiles(directory="frontend/dist"), name="static")
app.get("/")  # Serve index.html
---
Phase 7: Testing Plan
Test	Method
Frontend loads	Navigate to /, verify Vue app renders
Status API	Check console for /api/status call
Chat works	Send message, verify response
QR setup	Complete bunker setup flow
WebSocket	Verify real-time updates
Responsive	Test on mobile viewport
---
Phase 8: Bugs to Fix (After Refactor)
#	Bug	Fix
1	get_status() returns wrong format	Return {url: {connected: bool}}
2	Tool not called	Debug skill execution flow
3	Bunker timeout	Add async pending state
---
Timeline Estimate
Phase	Time
1-2: Setup & API	1-2 hours
3-4: Frontend core	3-4 hours
5: Styling	1-2 hours
6: Migration	1 hour
7: Testing	1-2 hours
8: Bug fixes	2-3 hours
Total	9-14 hours
---
Questions Before Starting
1. Frontend location: frontend/ in repo root, or nested in src/dumclaw/ui/? im not sure what are best principles
2. Build integration: Should npm run build auto-copy to dist/, or manual?  Auto
3. Dev server: Run separately (npm run dev + python -m dumclaw.main web), or combined (Vite proxy)? Run seperatly
4. Existing web.py endpoints: Any to remove/deprecate? not now