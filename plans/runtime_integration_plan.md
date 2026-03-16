# Runtime System Integration Plan

## Current Runtime Architecture Review

Based on the tools/skills/runtime/README.md, the DumClaw runtime consists of:

1. **Controller** (`controller.py`) - Entry point for skill execution
2. **Registry** (`registry.py`) - Skill discovery and loading
3. **Executor** (`executor.py`) - Compatibility wrapper enforcing Skill Execution Standard

## Integration Points for Modular LLM Skill

### 1. Skill Discovery and Loading
The LLM skill must be discoverable by `registry.py`:
- Create `tools/skills/llm/manifest.json` with proper metadata
- Ensure `execute.py` follows the required signature
- Skill will be automatically detected when placed in `tools/skills/llm/`

### 2. Execution Flow Integration
The LLM skill will integrate at the skill execution level:
```
User Input
    ↓
LLM Router (in llm skill)
    ↓
Controller.execute_skill('llm')
    ↓
Registry.discover_skills() → finds llm skill
    ↓
Registry.load_skill_entrypoint() → loads llm/execute.py
    ↓
Executor.run_skill() → enforces execution standard
    ↓
Skill.execute() → llm skill processes message
```

### 3. Skill Execution Standard Compliance
The LLM skill must support both execution modes:

#### Direct Input Mode
- Used when LLM provides final message
- `skill.execute(message)` where message is the user input

#### Hint-Based Execution Mode  
- Used when small model cannot produce final message
- `skill.execute(message_hint)` where hint guides local processing
- Skill internally generates persona response based on hint

### 4. Integration with Other Skills
The LLM skill needs to interact with other skills:
- Weather skill (`tools/skills/weather/`)
- Nostr note skill (`tools/skills/nostr_note/`)
- Nostr DM skill (`tools/skills/nostr_dm/`)

Integration approach:
- Use `discover_skills()` and `load_skill_entrypoint()` from runtime registry
- Execute skills through the standard runtime pipeline
- Handle skill availability gracefully with fallbacks

### 5. Configuration Integration
LLM skill configuration should:
- Be self-contained in `tools/skills/llm/config.py`
- Allow runtime toggling between LLM models (granite4:1b vs powerful)
- Support configuration updates without restart

### 6. Error Handling and Fallbacks
The LLM skill must:
- Gracefully handle LLM service unavailability
- Provide fallback responses when skills are unavailable
- Degrade to basic functionality when components fail
- Maintain backward compatibility with existing server.py expectations

## Implementation Plan

### Step 1: Create LLM Skill Structure
```
tools/skills/llm/
├── manifest.json
├── execute.py
├── router.py
├── persona.py
├── skill_integrator.py
└── config.py
```

### Step 2: Implement Core Components
- `manifest.json`: Define skill metadata and entrypoint
- `execute.py`: Main entrypoint following execution standard
- `router.py`: LLM decision-making with Ollama integration
- `persona.py`: Gerald persona implementation
- `skill_integrator.py`: Handle execution of other skills
- `config.py`: LLM configuration and model toggling

### Step 3: Ensure Runtime Compatibility
- Test skill discovery via `registry.discover_skills()`
- Verify entrypoint loading via `registry.load_skill_entrypoint()`
- Confirm execution through `executor.run_skill()`
- Validate both direct input and hint-based execution modes

### Step 4: Integrate with Existing Systems
- Update server.py to optionally use llm skill instead of direct llm.py imports
- Maintain backward compatibility layer
- Test toggle functionality between LLM modes

### Step 5: Validation and Testing
- Verify all existing functionality works through new skill
- Test skill chaining (LLM → weather → LLM for responses)
- Confirm error handling and fallback behavior
- Performance validation for both LLM modes

## Key Integration Considerations

### 1. Dependency Management
- LLM skill depends on: requests, json, time
- No circular dependencies with other skills
- Uses runtime registry for skill discovery (avoids direct imports)

### 2. Performance Optimization
- LLM skill should cache skill discoveries when appropriate
- Minimize overhead in execution path
- Support asynchronous operations where beneficial

### 3. Scalability
- Design for easy addition of new skills to LLM routing
- Support configuration-driven skill mappings
- Allow plugin-style extension of LLM capabilities

### 4. Monitoring and Observability
- Provide hooks for logging LLM decisions
- Track skill execution success/failure rates
- Enable debugging of LLM routing logic

This integration plan ensures the LLM skill becomes a first-class citizen in the DumClaw runtime ecosystem while maintaining full backward compatibility and following established architectural patterns.