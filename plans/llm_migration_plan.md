# LLM Migration Plan: From Monolithic llm.py to Modular Skill Architecture

## Current State Analysis

The current `llm.py` file contains:
1. LLM routing logic using Ollama (granite4:1b model)
2. Gerald persona implementation
3. Decision-making logic for actions: reply, note, weather, dm
4. Direct integration with skills via runtime registry
5. Backward compatibility wrappers for server.py

## Migration Strategy

### Phase 1: Create LLM Skill Module
Create a new skill directory: `tools/skills/llm/`

#### Required Files:
- `manifest.json` - Skill metadata
- `execute.py` - Main entrypoint following DumClaw Skill Execution Standard
- `router.py` - LLM decision-making logic
- `persona.py` - Gerald persona implementation
- `config.py` - LLM configuration

### Phase 2: Modular Components

#### 1. LLM Router (`tools/skills/llm/router.py`)
- Contains the `decide_action()` function
- Handles LLM calls to Ollama with retry logic
- Implements keyword fallback logic
- Returns structured decisions

#### 2. Persona Module (`tools/skills/llm/persona.py`)
- Contains Gerald persona prompt
- Implements `gerald_reply()` function
- Handles persona-specific response generation

#### 3. Skill Integration (`tools/skills/llm/skill_integrator.py`)
- Handles loading and executing other skills (weather, nostr_note, nostr_dm)
- Manages skill discovery and execution flow
- Provides unified interface for skill interactions

#### 4. Configuration (`tools/skills/llm/config.py`)
- OLLAMA_URL configuration
- Model selection (granite4:1b vs powerful LLM toggle)
- Retry settings and timeouts

#### 5. Main Entrypoint (`tools/skills/llm/execute.py`)
- Follows DumClaw Skill Execution Standard
- Accepts message input and returns (action, reply_text, extra) tuple
- Delegates to router and persona modules
- Handles skill execution orchestration

### Phase 3: Backward Compatibility Layer
Create compatibility wrappers in `llm.py` that:
1. Import and delegate to the new LLM skill
2. Maintain existing function signatures for server.py
3. Provide gradual migration path

### Phase 4: Integration with Runtime System
- Ensure the LLM skill follows DumClaw Skill Execution Standard
- Test skill discovery and loading via registry
- Verify execution through controller/executor pipeline

### Phase 5: Toggle Mechanism Enhancement
Enhance the publisher_mode toggle in server.py to:
- Support LLM power mode selection (granite4 vs powerful LLM)
- Allow runtime switching between LLM capabilities
- Maintain performance/resource tradeoffs

## Implementation Details

### New Skill Structure:
```
tools/skills/llm/
├── manifest.json
├── execute.py
├── router.py
├── persona.py
├── skill_integrator.py
└── config.py
```

### Key Interfaces:
1. `execute(message)` - Main skill entrypoint
2. `decide_action(user_prompt)` - LLM decision making
3. `gerald_reply(prompt)` - Persona response generation
4. `process_user_message(user_prompt)` - Full processing pipeline

### Configuration Options:
- LLM model selection (granite4:1b vs powerful alternative)
- Retry logic and timeout settings
- Fallback behavior configuration

## Testing Strategy
1. Unit tests for each modular component
2. Integration tests for skill execution flow
3. Backward compatibility verification with server.py
4. Performance comparison between LLM modes
5. Error handling and fallback validation

## Migration Steps
1. Create new llm skill directory and files
2. Implement router, persona, and skill integrator modules
3. Create backward compatibility layer in llm.py
4. Update server.py to use new skill when appropriate
5. Test toggle functionality and LLM mode switching
6. Verify all existing functionality remains intact
7. Document the new modular architecture