# Publisher Skill

A modular Nostr publisher skill for DumClaw that follows the DumClaw Skill Execution Standard.

## Features

- WebSocket-based Nostr relay publishing
- Thread-safe queue management
- NIP-17 DM support
- Modular architecture for easy maintenance
- Backward compatibility with existing publisher.py

## Usage

### Basic Note Publishing

```python
from tools.skills.runtime.registry import discover_skills, load_skill_entrypoint

publisher_skill = discover_skills().get('publisher')
if publisher_skill:
    publisher_func = load_skill_entrypoint(publisher_skill)
    publisher_func.execute("Hello Nostr!")
```

### Direct Function Access

```python
from tools.skills.publisher.execute import execute

execute("Hello Nostr!")
```

## Architecture

The skill is organized into modular components:

- `execute.py` - Main entrypoint and skill interface
- `publisher.py` - High-level API functions
- `websocket_handler.py` - WebSocket connection management
- `queue_manager.py` - Thread-safe queue operations
- `event_builder.py` - Nostr event creation
- `config.py` - Configuration management

## Integration with Runtime

This skill integrates with the DumClaw runtime system:

1. **Skill Discovery**: Automatically discovered by the runtime registry
2. **Execution Standard**: Follows the DumClaw Skill Execution Standard
3. **Compatibility**: Supports both direct input and hint-based execution
4. **Error Handling**: Graceful degradation for weak models

## Upgrade Path

### Current State (Dumb Mode)
- Uses 1b local model for decision making
- Basic Nostr publishing functionality
- Thread-safe operations

### Future Upgrades
- LLM integration for intelligent routing
- Enhanced error handling and recovery
- Advanced Nostr features (reactions, follows, etc.)
- Performance optimizations

## Configuration

Configuration is managed through `config.py`:

```python
PUBLISHER_CONFIG = {
    "relay_url": "wss://relay.snort.social",
    "ping_interval": 30,
    "ping_timeout": 10,
    "reconnect_delay": 3,
    "max_retries": 5
}
```

## Dependencies

- `websocket-client`
- `pynostr`