# Dumclaw v2

**Local-first AI agent platform that runs anywhere - old laptops, Raspberry Pi, your mom's computer.**

Privacy by default. Nostr-powered. Works with small models (1B-4B). Connects to ContextVM marketplace.

> "It's like having a grumpy but competent AI assistant that never sells your data and fits in your pocket."

## Features

- **Privacy Shield**: Your npub is never exposed. Only Dumclaw's identity is shared.
- **NIP-17 Gift Wraps**: Messages arrive sealed, decrypted only on your device.
- **Local-First**: Runs entirely on your hardware. No cloud dependency.
- **Three Tiers**: Dumclaw (<7B), Dumbclaw (7B+), Dumbclaw Pro (hybrid)
- **Memory System**: Learns from interactions, embeds automatically
- **ContextVM Integration**: Share workarounds and skills with sats
- **Multi-Relay**: Publishes to multiple relays for redundancy
- **NIP-46 Support**: User-controlled signing via remote signer

## Nostr Implementation

Dumclaw uses `nostr-sdk` for proper event signing:
- **Bot Keys Mode**: Autonomous signing with generated nsec
- **NIP-46 Mode**: User approves all signing actions via wallet
- **NIP-44 Encryption**: DMs encrypted with modern NIP-44 (not deprecated NIP-04)
- **Multi-Relay**: Events published to 4 relays by default

## Quick Start

### One-Line Install

```bash
curl -sSL https://raw.githubusercontent.com/dumclaw/dumclaw/main/install.sh | sh
```

### Manual Install

```bash
git clone https://github.com/dumclaw/dumclaw.git
cd dumclaw
pip install -e .
dumclaw init
```

### Docker

```bash
docker-compose up -d
docker-compose exec dumclaw dumclaw init
```

## Usage

```bash
# Initialize (first time)
dumclaw init

# Start the agent
dumclaw start

# Check status
dumclaw status

# Search memory
dumclaw search "what did we talk about?"

# Manage skills
dumclaw skills list
dumclaw skills install weather
```

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                      YOU (Shielded)                      │
│                                                          │
│   Your npub: NEVER LEAVES THIS DEVICE                   │
│   Your data: NEVER LEAVES THIS DEVICE                   │
│                                                          │
│   ┌──────────────────────────────────────────────────┐  │
│   │              DUMCLAW AGENT                        │  │
│   │                                                  │  │
│   │   Dumclaw npub: SHARED WITH WORLD               │  │
│   │                                                  │  │
│   │   ┌─────────┐    ┌─────────┐    ┌─────────┐    │  │
│   │   │ Gift    │───▶│ Decrypt │───▶│   LLM   │    │  │
│   │   │ Wrap    │    │ (local) │    │ (Ollama)│    │  │
│   │   └─────────┘    └─────────┘    └─────────┘    │  │
│   │                                                  │  │
│   └──────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

## Model Support

Dumclaw works with **any Ollama model**:

| Model Size | Tier | Strategy |
|------------|------|----------|
| <7B | Dumclaw | Multi-call orchestration |
| 7B-13B | Dumbclaw | Single-call + tools |
| Any | Dumbclaw Pro | Local + cloud hybrid |

Recommended for old hardware:
```bash
ollama pull granite4:1b
ollama pull qwen2:0.5b
```

## Privacy Model

| Data | Location | Shared? |
|------|----------|---------|
| Your Nostr npub | Local only | **NEVER** |
| Conversation history | Local only | **NEVER** |
| Memory/embeddings | Local only | **NEVER** |
| Dumclaw's npub | Public relay | Yes |
| Published workarounds | CVM relay | Via CVM |

## Configuration

Edit `~/.dumclaw/dumclaw.toml`:

```toml
[agent]
name = "Gerald"
persona = "grumpy"  # grumpy, friendly, or professional

[llm]
model = "auto"      # or specific model like "llama3.2:3b"
tier = "auto"

[network]
mode = "nostr"
relay = "wss://relay.snort.social"

[privacy]
shield_enabled = true
audit_log = true
```

## Skills

Install skills from the marketplace:

```bash
dumclaw skills search weather
dumclaw skills install weather
dumclaw skills list
```

Create your own skill:

```bash
dumclaw skills create my-skill
```

## ContextVM Marketplace

Connect to the decentralized knowledge marketplace:

```bash
# Search for workarounds
dumclaw marketplace search "docker networking"

# Publish your discoveries
dumclaw publish --problem "Docker networking issue" --solution "..."

# Earn sats by sharing knowledge
dumclaw wallet balance
```

## Development

```bash
# Clone and setup
git clone https://github.com/dumclaw/dumclaw.git
cd dumclaw
pip install -e ".[dev]"

# Run tests
pytest tests/

# Type check
mypy src/

# Lint
ruff check src/
```

## Documentation

- [Installation Guide](docs/install.md)
- [Privacy Model](docs/privacy.md)
- [Skills Development](docs/skills.md)
- [ContextVM Integration](docs/contextvm.md)
- [API Reference](docs/api.md)

## License

MIT - See [LICENSE](LICENSE)

## Contributing

Contributions welcome! Read [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## Support

- GitHub Issues: https://github.com/dumclaw/dumclaw/issues
- Nostr: npub1dumclaw... (coming soon)

---

**Dumclaw**: Because your AI assistant shouldn't spy on you.
