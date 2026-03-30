# Ongoing Tasks

## In Progress

- [ ] NIP-46 bunker connection - NOT FULLY WORKING:
  - QR setup succeeds (bunker responds with ack/encrypted key)
  - Reconnection fails with "Event loop is closed" SSL transport error
  - Paste URI flow also fails
  - Root cause: nested asyncio.run() calls in wizard.py + event loop corruption in web.py

## Todo

- [ ] Fix NIP-46 reconnection:
  - Fix nested asyncio.run() in wizard.py (lines 271, 291)
  - Fix broken event loop pattern in web.py (line 314 - creates loop but doesn't use it)
  - Fix connect params: should be [bunker_pubkey, secret] not [client_pubkey]
  - Test both QR and Paste URI flows

## Blocked

## Done

- Chat with Ollama SDK fixed (ChatResponse object handling)
- Model/npub display reads from config directly
- Relay loading from config instead of hardcoded
- Direct Ollama fallback when no agent
- UI cleanup: removed bunker button, renamed NIP-46→BUNKER tab
- Memory search inline in conversation panel header
- Chat input inside conversation panel
- Messages newest-first with proper alignment
- Relay panel card-style matching System Monitor
- Removed all "Gerald" references
- Memory search wired up:
  - Fixed OllamaClient.embed() to use correct API
  - Fixed parameter order in embed calls
  - Fixed embed() to be sync not async
  - Fixed EncryptedMemoryStore to return (dict, float) tuples
- Custom endpoint integration (PRO tier):
  - Created `src/dumclaw/llm/custom.py` with CustomLLMClient
  - OpenAI-compatible API support for cloud endpoints
  - Wired into `_process_message()` for PRO tier
  - Wired into `_get_models_json()` to list custom endpoint models
- Settings modal tabs completed:
  - Added `/api/filters/settings` GET/POST endpoints
  - Added `/api/privacy/settings` GET/POST endpoints
  - Added `/api/skills/list` and `/api/skills/toggle` endpoints
  - Filters tab: checkboxes save to config on change
  - Privacy tab: toggles save to config on click
  - Skills tab: dynamically loads from API
- Memory encryption:
  - AES-256-GCM encryption implemented
  - Key file `.dumclaw/.key` generated (32 bytes)
- Skills wired to LLM:
  - Updated `_process_message()` to load and pass tools
  - Added tool call handling loop (execute_skill, loop until no more calls)
  - Updated system prompts to list available tools
- Fixed Ollama tool calling:
  - Tool calls are in `response.message.tool_calls`, not `response.tool_calls`
  - Tool response uses `tool_name` instead of `tool_call_id`
  - Updated both `web.py` and `agent.py`
- System prompts now require "Done!" confirmation after tool execution
- Fixed asyncio.run() error in DMSkill (_resolve_recipient now async)
- Fixed import error in contacts.py (changed `from ..config` to `from dumclaw.config`)
- Added set_admin_npub skill for configuring admin via chat
- DMSkill now requires admin_npub (asks user if not set)
- DMs can only be sent to follows (contacts from Kind 3)
- All Nostr actions confirmed with "Done!" and hints
- Updated system prompts with NOSTR RULES section
- Real logging system implemented:
  - Added `self.logs` list and `log()` method to DumclawWeb
  - Added `/api/logs` endpoint
  - Logs tab loads dynamically from API

## Testing (Not Confirmed Working)

### NIP-46 Connection (BROKEN - see In Progress)
- Created `src/dumclaw/network/nip46_client.py` with Nip46Client class
- Uses NIP-44 for request encryption (not NIP-04)
- send_dm() uses user_pubkey for sending DMs
- Added `/api/dm` endpoint in web UI
- Bunker connection UI wired up (button, modal, status)
- Added bunker permission for admin_npub:
  - Nip46Client.save_admin_key() method
  - SetAdminSkill requests bunker approval before saving
  - Bot keys mode bypasses bunker permission
