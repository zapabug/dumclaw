# Ongoing Tasks

## GAME CHANGER: Amber-Approved Admin Actions

**Security breakthrough!** Dumclaw uses Amber (via bunker) for admin actions:
1. User says "set admin <npub>"
2. Dumclaw requests sign_event for kind 0 with admin tag
3. Bunker forwards to Amber
4. User approves in Amber (prevents prompt injection!)
5. Bunker signs and returns event
6. Dumclaw extracts admin npub, saves to config

**This prevents prompt injection attacks!** Even if Dumclaw is compromised and tries to set admin to attacker's npub, user will see the Amber prompt and won't sign.

## In Progress

### Amber-Approved Admin
- [x] sign_event flow for admin npub
- [x] Extract admin from signed event tags
- [x] Save to config after Amber approval
- [ ] Add `set_allowed` with same Amber flow

### Relay Connection Setup
- [x] Relays connect and receive events ✓
- [x] Kind 24133 subscription for bunker requests ✓

### NIP-46 Bunker Communication
- [x] Bunker connection established ✓
- [x] sign_event works with Amber ✓
- [ ] Paste URI flow

### DM Processing
- [ ] Test DM decryption and routing

## Todo

- [ ] Complete NIP-46 integration
- [ ] Complete DM listener with LLM processing
- [ ] Security audit: verify all inputs sanitized

## Done (Verified Working)

- RelayManager WebSocket connections - RELAYS CONNECT ✓
- DM subscriptions (kind 4) - receiving events ✓
- NIP-46 bunker request subscriptions (kind 24133) - subscribed ✓
- Sender filtering (admin_npub, allowed_npubs) - code in place
- Self-DM filtering (prevents loops) - code in place
- QR setup flow (bunker → Dumclaw works)
- p-tag in NIP-46 events (per spec)
- connect_to_bunker() with proper relay selection
- Session persistence (client_nsec, bunker_pubkey, relays)
- agent.npub saving for Dumclaw identity
- signing.relays config key
- Relay status UI now uses actual relays from config
- Relay manager starts before uvicorn (timing fix)
- DM handler decrypts before checking sender auth
- **Amber-Approved Admin Actions** - GAME CHANGER!
  - set_admin uses sign_event via bunker → Amber
  - User approves in Amber (prevents prompt injection!)
  - Admin npub extracted from signed event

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
