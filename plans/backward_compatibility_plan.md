# Backward Compatibility Layer Plan

## Objective
Create a compatibility layer that allows the existing monolithic `llm.py` and `old_publisher.py` to be gradually replaced by modular skills while maintaining full backward compatibility with existing integrations (particularly server.py).

## Current Dependencies to Maintain

### From server.py:
1. `from llm import decide_tool, gerald_reply`
2. `decide_tool(message)` function call
3. `gerald_reply(message)` function call
4. `from tools.skills.publisher.execute import execute`
5. `execute(message)` function call

### From other potential integrations:
- Direct imports of functions from llm.py
- Direct imports of functions from old_publisher.py
- Any external scripts or tools that depend on the current interfaces

## Backward Compatibility Strategy

### 1. For llm.py → LLM Skill Migration

Keep the existing `llm.py` file but transform it into a compatibility shim:

```python
# llm.py (backward compatibility layer)
"""
Backward compatibility layer for LLM functionality.
Delegates to the new modular LLM skill while maintaining original interfaces.
"""

# Try to import from the new modular skill first
try:
    from tools.skills.llm.router import decide_action
    from tools.skills.llm.persona import gerald_reply
    from tools.skills.llm.execute import execute as llm_skill_execute
    NEW_LLM_SKILL_AVAILABLE = True
except ImportError:
    NEW_LLM_SKILL_AVAILABLE = False

# Fallback to original implementation if new skill not available
if not NEW_LLM_SKILL_AVAILABLE:
    # Original llm.py implementation goes here (minimal version for fallback)
    import json
    import requests
    import time
    
    OLLAMA_URL = "http://localhost:11434/api/generate"
    
    # ... [original implementation] ...
    
    def decide_tool(user_prompt):
        # Original implementation
        pass
        
    def gerald_reply(prompt, max_tokens=60):
        # Original implementation
        pass

# New implementations that delegate to modular skill
def decide_tool(user_prompt):
    """Backward compatible decide_tool function."""
    if NEW_LLM_SKILL_AVAILABLE:
        # Map new decision format to legacy format
        decision = decide_action(user_prompt)
        action = decision.get("action", "reply")
        if action == "weather":
            return "weather"
        return "none"  # Legacy format
    else:
        # Use original implementation
        return _original_decide_tool(user_prompt)

def gerald_reply(prompt, max_tokens=60):
    """Backward compatible gerald_reply function."""
    if NEW_LLM_SKILL_AVAILABLE:
        return _original_gerald_reply(prompt, max_tokens)  # Delegate to skill's persona
    else:
        # Use original implementation
        return _original_gerald_reply(prompt, max_tokens)

# Optional: Provide access to new enhanced functionality
def get_llm_skill():
    """Get access to the new LLM skill for enhanced functionality."""
    if NEW_LLM_SKILL_AVAILABLE:
        from tools.skills.llm.execute import execute
        return execute
    return None
```

### 2. For old_publisher.py → Publisher Skill Migration

Keep the existing `old_publisher.py` file but transform it into a compatibility shim:

```python
# old_publisher.py (backward compatibility layer)
"""
Backward compatibility layer for publisher functionality.
Delegates to the new modular publisher skill while maintaining original interfaces.
"""

# Try to import from the new modular skill first
try:
    from tools.skills.publisher.execute import execute as publisher_execute
    from tools.skills.publisher.publisher import (
        start_publisher,
        send_note,
        send_note_tagged,
        send_dm,
        publish_event
    )
    NEW_PUBLISHER_SKILL_AVAILABLE = True
except ImportError:
    NEW_PUBLISHER_SKILL_AVAILABLE = False

# Fallback to original implementation if new skill not available
if not NEW_PUBLISHER_SKILL_AVAILABLE:
    # Original old_publisher.py implementation goes here
    import websocket
    import threading
    import queue
    import json
    import time
    
    # ... [original implementation] ...
    
    def start_publisher():
        # Original implementation
        pass
        
    def publish_event(event_dict):
        # Original implementation
        pass
        
    def send_note(text):
        # Original implementation
        pass
        
    # ... [other original functions] ...

# New implementations that delegate to modular skill
def start_publisher():
    """Backward compatible start_publisher function."""
    if NEW_PUBLISHER_SKILL_AVAILABLE:
        # The publisher skill starts automatically when needed
        # or we can explicitly start it
        from tools.skills.publisher.publisher import start_publisher as new_start_publisher
        new_start_publisher()
    else:
        # Use original implementation
        _original_start_publisher()

def publish_event(event_dict):
    """Backward compatible publish_event function."""
    if NEW_PUBLISHER_SKILL_AVAILABLE:
        from tools.skills.publisher.publisher import publish_event as new_publish_event
        new_publish_event(event_dict)
    else:
        # Use original implementation
        _original_publish_event(event_dict)

def send_note(text):
    """Backward compatible send_note function."""
    if NEW_PUBLISHER_SKILL_AVAILABLE:
        from tools.skills.publisher.publisher import send_note as new_send_note
        new_send_note(text)
    else:
        # Use original implementation
        _original_send_note(text)

def send_note_tagged(text, tagged_pubkey):
    """Backward compatible send_note_tagged function."""
    if NEW_PUBLISHER_SKILL_AVAILABLE:
        from tools.skills.publisher.publisher import send_note_tagged as new_send_note_tagged
        new_send_note_tagged(text, tagged_pubkey)
    else:
        # Use original implementation
        _original_send_note_tagged(text, tagged_pubkey)

def send_dm(recipient_pubkey, text, reply_to=None):
    """Backward compatible send_dm function."""
    if NEW_PUBLISHER_SKILL_AVAILABLE:
        from tools.skills.publisher.publisher import send_dm as new_send_dm
        new_send_dm(recipient_pubkey, text, reply_to)
    else:
        # Use original implementation
        _original_send_dm(recipient_pubkey, text, reply_to)

# Optional: Provide access to new enhanced functionality
def get_publisher_skill():
    """Get access to the new publisher skill for enhanced functionality."""
    if NEW_PUBLISHER_SKILL_AVAILABLE:
        from tools.skills.publisher.execute import execute
        return execute
    return None
```

## Implementation Approach

### Phase 1: Create Compatibility Shims
1. Transform `llm.py` into a backward compatibility layer that delegates to new LLM skill
2. Transform `old_publisher.py` into a backward compatibility layer that delegates to new publisher skill
3. Preserve all original function signatures and behaviors

### Phase 2: Gradual Migration
1. New functionality goes into modular skills
2. Existing code continues to work unchanged
3. Toggle between old and new implementations via import success detection
4. Optionally expose new skill access for enhanced functionality

### Phase 3: Feature Parity
1. Ensure all original functions work identically
2. Add new capabilities to modular skills without breaking compatibility
3. Allow selective use of new features when desired

### Phase 4: Eventual Deprecation
1. Once compatibility layer is stable, plan for removal of original implementations
2. Provide migration path for direct users of the old modules
3. Document the transition process

## Benefits of This Approach

1. **Zero Downtime Migration**: Existing code continues to work during transition
2. **Gradual Adoption**: Teams can migrate at their own pace
3. **Risk Mitigation**: Easy rollback if issues arise with new implementation
4. **Enhanced Functionality**: New skills can offer more capabilities without breaking existing code
5. **Clear Migration Path**: Well-defined process for moving from monolithic to modular

## Testing Strategy for Compatibility Layer

1. **Function Signature Testing**: Verify all original functions have identical signatures
2. **Behavioral Testing**: Ensure outputs match original implementations for given inputs
3. **Integration Testing**: Verify server.py and other integrations work unchanged
4. **Fallback Testing**: Confirm fallback to original works when new skill unavailable
5. **Performance Testing**: Ensure compatibility layer doesn't add significant overhead
6. **Edge Case Testing**: Handle import errors, missing dependencies gracefully

This backward compatibility layer enables a smooth transition from the monolithic architecture to the modular skill-based system while preserving all existing functionality.