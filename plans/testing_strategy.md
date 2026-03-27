# Testing Strategy for Migration to Modular Skills

## Overview
This document outlines the testing strategy for migrating from monolithic `llm.py` and `old_publisher.py` to modular skills while maintaining backward compatibility.

## Test Categories

### 1. Unit Testing
Test individual components in isolation.

#### LLM Skill Components:
- `tools/skills/llm/router.py`: Test decision making logic
- `tools/skills/llm/persona.py`: Test Gerald response generation
- `tools/skills/llm/skill_integrator.py`: Test skill execution orchestration
- `tools/skills/llm/config.py`: Test configuration loading and validation

#### Publisher Skill Components:
- `tools/skills/publisher/websocket_handler.py`: Test WebSocket connection management
- `tools/skills/publisher/queue_manager.py`: Test thread-safe queue operations
- `tools/skills/publisher/event_builder.py`: Test Nostr event creation (notes, tagged notes, DMs)
- `tools/skills/publisher/publisher.py`: Test high-level API functions

### 2. Integration Testing
Test how components work together.

#### LLM Skill Integration:
- LLM skill → Runtime registry discovery and loading
- LLM skill → Runtime executor compatibility wrapper
- LLM skill → Other skills (weather, nostr_note, nostr_dm)
- LLM skill → Server.py integration (both modes)

#### Publisher Skill Integration:
- Publisher skill → Runtime registry discovery and loading
- Publisher skill → Runtime executor compatibility wrapper
- Publisher skill → Server.py publisher mode toggle
- Publisher skill → WebSocket relay communication

### 3. Backward Compatibility Testing
Ensure existing code continues to work.

#### llm.py Compatibility Layer:
- `decide_tool()` function returns same values as original
- `gerald_reply()` function returns same outputs as original
- All existing imports and function calls work unchanged
- Fallback to original implementation when new skill unavailable

#### old_publisher.py Compatibility Layer:
- All original functions (`start_publisher`, `publish_event`, `send_note`, etc.) work identically
- Backward compatibility with existing integrations
- Fallback to original implementation when new skill unavailable

### 4. Runtime System Testing
Test integration with DumClaw skills runtime.

- Skill discovery via `tools/skills/runtime/registry.py`
- Skill loading via `tools/skills/runtime/registry.py`
- Execution via `tools/skills/runtime/controller.py`
- Compatibility wrapper via `tools/skills/runtime/executor.py`
- Both direct input and hint-based execution modes

### 5. Toggle Functionality Testing
Test the publisher mode toggle in server.py.

- Publisher mode switching works correctly
- LLM power mode selection (granite4:1b vs powerful LLM)
- State persistence across requests
- Proper routing to appropriate processing path

### 6. End-to-End Testing
Test complete workflows.

#### LLM Workflow:
1. User message received by server.py
2. LLM skill processes message (routing + persona + skill execution)
3. Appropriate skill executed (weather, note, dm)
4. Response returned to user

#### Publisher Workflow:
1. Publisher mode enabled in server.py
2. User message sent to publisher skill
3. Message published to Nostr relay
4. Confirmation returned to user

### 7. Performance Testing
Ensure migration doesn't introduce significant overhead.

- Response time comparison between old and new implementations
- Memory usage profiling
- Concurrent request handling
- Load testing under various conditions

### 8. Error Handling and Fallback Testing
Test resilience and graceful degradation.

- LLM service unavailable scenarios
- Skill loading failures
- Network connectivity issues
- Invalid input handling
- Configuration errors

## Test Environment Setup

### Required Tools:
- Python testing framework (pytest or unittest)
- Mocking libraries for external dependencies
- Test doubles for external services (Ollama, Nostr relays)
- Coverage measurement tools

### Test Data:
- Sample user messages for each action type
- Mock LLM responses
- Mock Nostr event data
- Configuration test cases

## Implementation Approach

### Phase 1: Component-Level Tests
1. Create test files for each new module
2. Implement unit tests for individual functions
3. Mock external dependencies
4. Achieve high code coverage for new components

### Phase 2: Integration Tests
1. Test skill discovery and loading
2. Test runtime execution pipeline
3. Test skill-to-skill interactions
4. Test server.py integrations

### Phase 3: Compatibility Tests
1. Create test suites that validate backward compatibility
2. Compare outputs of old vs new implementations
3. Test fallback mechanisms
4. Verify no regressions in existing functionality

### Phase 4: End-to-End Tests
1. Test complete user workflows
2. Simulate real-world usage scenarios
3. Validate toggle functionality
4. Test error conditions and recovery

### Phase 5: Performance and Load Tests
1. Baseline performance measurements
2. Compare old vs new implementation performance
3. Identify and address bottlenecks
4. Validate system stability under load

## Test File Organization

```
tests/
├── test_llm_skill/
│   ├── test_router.py
│   ├── test_persona.py
│   ├── test_skill_integrator.py
│   └── test_config.py
├── test_publisher_skill/
│   ├── test_websocket_handler.py
│   ├── test_queue_manager.py
│   ├── test_event_builder.py
│   └── test_publisher.py
├── test_backward_compatibility/
│   ├── test_llm_compatibility.py
│   └── test_publisher_compatibility.py
├── test_runtime_integration/
│   ├── test_skill_discovery.py
│   ├── test_executor_wrapper.py
│   └── test_controller_integration.py
├── test_end_to_end/
│   ├── test_llm_workflow.py
│   └── test_publisher_workflow.py
└── test_performance/
    ├── test_response_times.py
    └── test_load_handling.py
```

## Success Criteria

1. **Functionality**: All existing features work identically after migration
2. **Compatibility**: Zero breaking changes for existing integrations
3. **Performance**: No significant degradation in response times
4. **Reliability**: Proper error handling and fallback mechanisms
5. **Maintainability**: Clear separation of concerns in modular design
6. **Extensibility**: Easy to add new skills and LLM capabilities
7. **Testability**: High test coverage with automated test suite

## Risk Mitigation

1. **Feature Flags**: Use configuration to enable/disable new skills
2. **Gradual Rollout**: Allow switching between old and new implementations
3. **Comprehensive Logging**: Add detailed logging for debugging
4. **Rollback Plan**: Keep original files available for quick reversion
5. **Monitoring**: Add metrics to track skill execution and performance

This testing strategy ensures a safe, reliable migration to the modular skill architecture while preserving all existing functionality and enabling future enhancements.