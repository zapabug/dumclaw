# Ongoing Tasks

## In Progress

## Todo

- [ ] Investigate: verify LLM uses skill vs bypassing it

## Blocked

- [ ] Audit web.py for direct config writes (prompt injection risk) - NO direct admin_npub writes found

## Done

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
- Memory search wired up and tested:
  - Fixed OllamaClient.embed() to use correct API (client.embed not client.embeddings)
  - Fixed parameter order in embed calls (model, text)
  - Fixed embed() to be sync not async
  - Fixed EncryptedMemoryStore to return (dict, float) tuples for search results
- Custom endpoint integration (PRO tier):
  - Created `src/dumclaw/llm/custom.py` with CustomLLMClient
  - OpenAI-compatible API support for cloud endpoints
  - Wired into `_process_message()` for PRO tier
  - Wired into `_get_models_json()` to list custom endpoint models
  - Exports via `llm/__init__.py`
- Settings modal tabs completed:
  - Added `/api/filters/settings` GET/POST endpoints
  - Added `/api/privacy/settings` GET/POST endpoints
  - Added `/api/skills/list` and `/api/skills/toggle` endpoints
  - Filters tab: checkboxes save to config on change
  - Privacy tab: toggles save to config on click
  - Skills tab: dynamically loads from API
- Bunker connection flow wired up:
  - Added "Connect Bunker" button to BUNKER tab in settings modal
  - Added `openSetupModal()` function
  - Added `loadBunkerStatus()` to show connection status
  - Button triggers QR code flow via `startSetup()`
- Memory encryption verified:
  - AES-256-GCM encryption working
  - Key file `.dumclaw/.key` generated (32 bytes)
  - Encryption/decryption round-trip tested
- NIP-46 DM functionality (Bunker.md compliant):
  - Created `src/dumclaw/network/nip46_client.py` with Nip46Client class
  - Uses NIP-44 for request encryption (not NIP-04)
  - Correct handshake flow:
    1. Generate temp keypair
    2. Connect with params = [temp_pubkey] (no secret for QR flow)
    3. Wait for response.result === "ack"
    4. Call get_public_key with empty params []
    5. Response.result contains actual user pubkey (not passphrase pubkey)
  - send_dm() uses user_pubkey for sending DMs
  - Added `/api/dm` endpoint in web UI
  - Exports via `network/__init__.py`
- Skills wired to LLM:
  - Updated `_process_message()` to load and pass tools
  - Added tool call handling loop (execute_skill, loop until no more calls)
  - Updated system prompts to list available tools
  - DMSkill (`send_dm`) now exposed to LLM
- Fixed Ollama tool calling:
  - Tool calls are in `response.message.tool_calls`, not `response.tool_calls`
  - Tool response uses `tool_name` instead of `tool_call_id`
  - Updated both `web.py` and `agent.py`
  - Updated `docs/ollama.md` with correct format
- System prompts now require "Done!" confirmation after tool execution
- Fixed asyncio.run() error in DMSkill (_resolve_recipient now async)
- Fixed import error in contacts.py (changed `from ..config` to `from dumclaw.config`)
- Added set_admin_npub skill for configuring admin via chat
- DMSkill now requires admin_npub (asks user if not set)
- DMs can only be sent to follows (contacts from Kind 3)
- All Nostr actions confirmed with "Done!" and hints
- Updated system prompts with NOSTR RULES section
- Added bunker permission for admin_npub:
  - Nip46Client.save_admin_key() method for requesting bunker permission
  - SetAdminSkill requests bunker approval before saving admin_npub
  - Prevents prompt injection attacks
  - Bot keys mode bypasses bunker permission
- Real logging system implemented:
  - Added `self.logs` list and `log()` method to DumclawWeb
  - Added `/api/logs` endpoint (returns latest 20 logs, newest first)
  - Logs tab now loads dynamically from API
  - Logs displayed with timestamp, level, and message
