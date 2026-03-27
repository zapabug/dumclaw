# Privacy Model

## Overview

Dumclaw implements **privacy by default**. Your identity stays on your device.

## The Shield

```
┌─────────────────────────────────────────────────────────┐
│                      YOUR DEVICE                         │
│                                                          │
│   ┌─────────────────────────────────────────────────┐   │
│   │  Your npub: LOCAL ONLY (NEVER TRANSMITTED)     │   │
│   └─────────────────────────────────────────────────┘   │
│                                                          │
│   ┌─────────────────────────────────────────────────┐   │
│   │                 DUMCLAW AGENT                    │   │
│   │                                                  │   │
│   │   Dumclaw npub: PUBLIC                          │   │
│   │   (used for all Nostr communication)             │   │
│   │                                                  │   │
│   │   ┌─────────────────────────────────────────┐   │   │
│   │   │  NIP-17 Gift Wraps                     │   │   │
│   │   │                                         │   │   │
│   │   │  You ──▶ [encrypted gift wrap] ──▶ Relay│   │   │
│   │   │              │                          │   │   │
│   │   │              ▼                          │   │   │
│   │   │        Dumclaw decrypts locally         │   │   │
│   │   │        (your npub never leaves device) │   │   │
│   │   └─────────────────────────────────────────┘   │   │
│   │                                                  │   │
│   └─────────────────────────────────────────────────┘   │
│                                                          │
└─────────────────────────────────────────────────────────┘
```

## What Stays Local

| Data | Location | Shared? |
|------|----------|---------|
| User's Nostr npub | Local | **NEVER** |
| User's private key | Local | **NEVER** |
| Conversation history | Local | **NEVER** |
| Memory/embeddings | Local | **NEVER** |
| User's contacts | Local | **NEVER** |
| Wallet seed | Local | **NEVER** |

## What Dumclaw Shares

| Data | Purpose | How |
|------|---------|-----|
| Dumclaw's npub | Identity | Public relay |
| Published workarounds | CVM marketplace | CVM relay |
| Skill announcements | Discovery | Public relay |
| ContextVM queries | Marketplace | CVM relay |

## Gift Wraps (NIP-17)

Gift wraps encrypt your message so only Dumclaw can read it:

1. **You create**: Message encrypted with Dumclaw's npub
2. **Relay stores**: Encrypted blob (your npub not exposed)
3. **Dumclaw decrypts**: Using ephemeral key (on your device)

### Technical Details

```python
# Gift wrap creation (on your device)
wrap = create_gift_wrap(
    content=your_message,
    recipient_pubkey=dumclaw_npub,  # Only this is shared
    sender_privkey=your_nsec  # Never transmitted
)

# Relay stores: wrap (not your npub)
publish_to_relay(wrap)

# Dumclaw decrypts locally
content = unwrap_gift(wrap, dumclaw_nsec)
```

## Relay-Level Filtering (Advanced)

For power users, run local strfry relay:

```bash
# Enable in config
[network.strfry]
enabled = true
url = "http://localhost:7777"

# Policy: only allow gift wraps
[network.strfry.policy]
gift_wrap_filter = true
require_p_tag = true
```

Benefits:
- Malicious events rejected before decryption
- Lower bandwidth (no spam)
- Smaller database
- Defense in depth

## Audit Logging

Enable privacy audit log:

```toml
[privacy]
audit_log = true
log_path = "~/.dumclaw/logs/privacy.log"
```

Log entries:
```
2024-01-15 10:30:45 [WARN] Potential npub detected in output
2024-01-15 10:30:46 [REDACTED] npub1abc... at position 142
2024-01-15 11:00:00 [OK] No identity leaks in response
```

## Privacy Checklist

- [ ] Generated new Dumclaw key (don't reuse existing)
- [ ] Gift wraps enabled in config
- [ ] Privacy shield set to "always"
- [ ] Audit log enabled
- [ ] Checked relay is not logging sensitive data
- [ ] User npub never imported to Dumclaw
