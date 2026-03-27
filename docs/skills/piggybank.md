# PiggyBank Skill

NIP-47 Nostr Wallet Connect provider for Dumclaw. Transforms Dumclaw into a "piggie bank" that accepts payments via Lightning for AI services.

## Overview

PiggyBank exposes Dumclaw's capabilities as a NIP-47 wallet service, allowing users to:

- Pay sats for DM replies
- Purchase code snippets
- Pay for compute time
- Integrate with paid MCP tools

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                      Dumclaw Core                       │
│  - NIP-46 signing (Amber)                              │
│  - AI/DM processing (LLM)                              │
│  - Memory system                                       │
└─────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────┐
│                   PiggyBank Skill                      │
│  - Exposes capabilities as MCP tools                   │
│  - CEP-8 pricing middleware                            │
│  - NIP-47 protocol handler (via ContextVM SDK)        │
│  - Fixed pricing per action                            │
└─────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────┐
│                    npub.cash                           │
│              (Lightning ↔ eCash bridge)               │
└─────────────────────────────────────────────────────────┘
```

## Pricing

| Action | Price (sats) |
|--------|--------------|
| DM reply | 10 |
| Code snippet | 50 |
| Compute time (per minute) | 100 |
| MCP tool call | 5-500 (dynamic) |

## Connection URI

PiggyBank generates `nostr+walletconnect://` URIs for clients:

```
nostr+walletconnect://<dumclaw_pubkey>?relay=wss://relay.damus.io&secret=<client_secret>
```

Clients use this URI to connect and pay for services.

## Dependencies

- ContextVM SDK (`@contextvm/sdk`)
- NIP-44 encryption support
- npub.cash account for Lightning/eCash

## Manifest

```json
{
  "name": "piggybank",
  "version": "1.0.0",
  "description": "NIP-47 wallet provider - turn Dumclaw into a Lightning-powered piggie bank",
  "category": "payments",
  "tier": "optional",
  "price_sats": 0,
  "actions": [
    {
      "name": "dm_reply",
      "description": "AI-powered DM response",
      "price_sats": 10
    },
    {
      "name": "code_snippet",
      "description": "Generate code snippets",
      "price_sats": 50
    },
    {
      "name": "compute_minute",
      "description": "Compute time (per minute)",
      "price_sats": 100
    }
  ],
  "requires": [
    "npubcash_account",
    "lightning_wallet"
  ]
}
```

## Configuration

```json
{
  "piggybank": {
    "enabled": true,
    "npubcash_url": "https://npub.cash",
    "mint_url": "https://mint.sathorn.net",
    "pricing": {
      "dm_reply": 10,
      "code_snippet": 50,
      "compute_per_minute": 100
    },
    "relays": [
      "wss://relay.damus.io",
      "wss://nos.lol"
    ]
  }
}
```

## CLI Commands

```bash
# Enable piggybank
dumclaw config set piggybank.enabled true

# Connect npub.cash
dumclaw piggybank connect --provider npub.cash

# Generate connection URI for sharing
dumclaw piggybank uri --client-name "alice-phone"

# View earnings
dumclaw piggybank balance

# List connected clients
dumclaw piggybank clients
```

## NIP-47 Methods Supported

| Method | Description |
|--------|-------------|
| `get_info` | Wallet info and capabilities |
| `get_balance` | Current balance |
| `make_invoice` | Create invoice to receive sats |
| `pay_invoice` | Pay external invoice |
| `list_transactions` | Transaction history |

## Security

- Unique keys per client connection
- NIP-44 encryption for all payloads
- Client permissions configurable
- Spending limits per client

## Future Enhancements

- Subscription tiers (free/paid/premium)
- Per-user pricing rules
- Multiple Lightning backends
- Analytics dashboard
