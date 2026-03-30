# DM Skills Documentation

## Overview

Dumclaw supports sending encrypted DMs via the `send_dm` skill. DMs are restricted to contacts only for security.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Dumclaw Agent                           │
├─────────────────────────────────────────────────────────────┤
│  User: "DM admin: I like pizza"                           │
│                    │                                        │
│                    ▼                                        │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              LLM (with tools)                         │  │
│  │                                                  │  │
│  │  Skill: send_dm(recipient=None, message="...")    │  │
│  └─────────────────────────────────────────────────────┘  │
│                    │                                        │
│                    ▼                                        │
│  ┌─────────────────────────────────────────────────────┐  │
│  │                 DMSkill                               │  │
│  │                                                  │  │
│  │  1. Resolve recipient (admin_npub if None)        │  │
│  │  2. Validate against contacts.json                 │  │
│  │  3. Send via NIP-46 or bot_keys                  │  │
│  │  4. Queue if network fails                       │  │
│  └─────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## Contact Management

### Source
Contacts come from **Kind 3 events** (Nostr contact lists) published by the admin.

### Configuration
```toml
[security]
admin_npub = "npub1xxx..."  # Admin's public key
```

### Flow
1. Admin publishes Kind 3 event with contact list
2. Dumclaw fetches Kind 3 from relays using admin's pubkey
3. Contacts stored in `~/.dumclaw/contacts.json`
4. Cached until refresh requested

### Sync Triggers
- On-demand when recipient not found
- When contacts.json is empty
- Via CLI: `dumclaw contacts sync`

## DM Rules

| Scenario | Behavior |
|----------|----------|
| No admin_npub configured | Prompt user to set admin_npub |
| No recipient specified | DM goes to admin_npub |
| Recipient in contacts | DM sent successfully |
| Recipient not in contacts | Error: "Not a contact" |
| Network fails | DM queued to pending_dms.json |
| Network restored | Pending DMs auto-retry |

## Skill Definition

```json
{
  "name": "send_dm",
  "description": "Send an encrypted DM to a Nostr contact. If no recipient is specified, the DM is sent to the admin. The recipient must be in your contacts list.",
  "parameters": {
    "message": {
      "type": "string",
      "description": "The message content to send"
    },
    "recipient": {
      "type": "string", 
      "description": "Optional recipient name or pubkey. If not specified, sends to admin."
    }
  },
  "required": ["message"]
}
```

## Usage Examples

### DM Admin (default)
```
User: "tell them I like pizza"
Agent: *uses send_dm with recipient=None, message="I like pizza"*
Result: DM sent to admin_npub
```

### DM Specific Contact
```
User: "DM alice: hello"
Agent: *looks up alice in contacts, gets pubkey*
Result: DM sent to alice's pubkey
```

### Error Cases
```
User: "DM bob: hello"
Agent: *bob not in contacts*
Result: "Recipient 'bob' not found in contacts. Add them via Kind 3 contact list first."
```

## Signing Methods

### NIP-46 Bunker (preferred)
```toml
[signing]
mode = "nip46"
bunker_pubkey = "hex..."
bunker_secret = "base64..."
```

### Local Bot Keys
```toml
[signing]
mode = "bot_keys"

[agent]
nsec = "hex..."  # Private key for signing
```

## Pending DMs

Failed DMs are queued in `~/.dumclaw/pending_dms.json`:
```json
[
  {
    "recipient": "hex...",
    "message": "Hello!",
    "timestamp": "2026-03-30T12:00:00",
    "attempts": 1
  }
]
```

Retry logic:
- Max 10 attempts
- Exponential backoff recommended
- Drops after max attempts

## CLI Commands

```bash
# Set admin npub
dumclaw config set security.admin_npub "npub1xxx..."

# Sync contacts
dumclaw contacts sync

# Check contacts
dumclaw contacts list

# Retry pending DMs
dumclaw dm retry

# Clear pending DMs
dumclaw dm clear
```

## Security Model

1. **Contact restriction** - Only approved contacts can receive DMs
2. **Admin control** - Contacts come from admin's Kind 3
3. **NIP-04 encryption** - All DMs encrypted end-to-end
4. **No direct key exposure** - Bunker mode keeps keys off-device
5. **Queue for reliability** - DMs persist until successful delivery
