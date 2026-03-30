# Ongoing Tasks

## In Progress

### Relay Connection Setup
- [ ] Test Dumclaw establishes WebSocket connections to relays on startup
- [ ] Test RelayManager connects to configured relays
- [ ] Test relay status displays in UI (not hardcoded)
- [ ] Test relay connection status indicator works
- [ ] Test DM subscription is created and active

### NIP-46 Bunker Communication
- [ ] Test bunker reconnection works (Dumclaw → Bunker)
- [ ] Test Paste URI flow works
- [ ] Verify bunker responds to requests

### DM Processing
- [ ] Test DM decryption (nip46 and bot_keys modes)
- [ ] Test DM routing to LLM

## Todo

- [ ] Complete NIP-46 integration
- [ ] Complete DM listener with LLM processing
- [ ] Security audit: verify all inputs sanitized

## Done (Verified Working)

- RelayManager WebSocket connections (tested standalone)
- DM subscriptions (kind 4) - subscribed to relays
- Sender filtering (admin_npub, allowed_npubs) - code in place
- Self-DM filtering (prevents loops) - code in place
- QR setup flow (bunker → Dumclaw works)
- p-tag in NIP-46 events (per spec)
- get_dumclaw_pubkey() method
- connect_to_bunker() with proper relay selection
- Session persistence (client_nsec, bunker_pubkey, relays)
- agent.npub saving for Dumclaw identity
- signing.relays config key
- Relay status UI now uses actual relays from config

## Testing (Not Confirmed Working)

### NIP-46 / Bunker
- Bunker reconnection (Dumclaw → Bunker) - untested
- Paste URI flow - untested
- QR flow reconnection - untested

### Other Features
- Chat with Ollama SDK
- Model/npub display
- Memory search and encryption
- Custom endpoint integration
- Settings modal tabs
- Skills wired to LLM
- System prompts
- Real logging system
- Bunker permission for admin_npub
