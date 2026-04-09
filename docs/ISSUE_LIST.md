# Dumclaw Issue List

## Priority: CRITICAL (Fix Before Production)

### Issue #1: Blocking asyncio.run() in Tool Execution
**File**: `src/dumclaw/skills/__init__.py:172`
**Severity**: CRITICAL
**Description**: Tool functions use `asyncio.run()` which blocks the event loop. Creates new event loop on every call, causes performance issues under load.
```python
def tool_function(**kwargs: Any) -> Any:
    return asyncio.run(execute_skill(skill_name, **kwargs))
```
**Fix**: Use proper async wrapper or execute in thread pool.

---

### Issue #2: No Token Budget / Context Management
**Files**: `src/dumclaw/runtime/agent.py`, `src/dumclaw/brain/`
**Severity**: CRITICAL
**Description**: No token budget tracking, no tool result decay, no conversation compaction. Will cause context overflow on 22b local model.
**Fix**: Implement token budget + tool decay (see TENEX_PATTERNS_PLAN.md).

---

## Priority: HIGH

### Issue #3: Missing Error Handling in Agent Chat
**File**: `src/dumclaw/runtime/agent.py:150,174`
**Severity**: HIGH
**Description**: LLM calls and skill execution have no try/except. Any failure crashes entire chat.
```python
response: dict[str, Any] = self.llm_client.chat(...)  # No error handling
result = await execute_skill(name, **args)  # No error handling
```
**Fix**: Wrap in try/except, return graceful error messages.

---

### Issue #4: Duplicated Tool Selection Logic
**Files**: `src/dumclaw/brain/tool_selector.py`, `src/dumclaw/brain/intent_router.py`
**Severity**: HIGH
**Description**: Two files with nearly identical keyword-to-tool mappings. `KEYWORD_TOOLS` in tool_selector.py and `keyword_tool_map` in intent_router.py contain same data.
**Fix**: Consolidate to single source of truth.

---

### Issue #5: Session Temp Memory Leak
**File**: `src/dumclaw/memory_v2/memory_manager.py:121-144`
**Severity**: HIGH
**Description**: If app crashes before `end_session()` is called, temp files remain forever. No cleanup on abnormal exit.
**Fix**: Add session recovery/cleanup on startup.

---

## Priority: MEDIUM

### Issue #6: Duplicated Encryption Logic
**Files**: `src/dumclaw/memory/encrypted_store.py`, `src/dumclaw/memory_v2/raw_store.py`
**Severity**: MEDIUM
**Description**: Two separate encryption implementations using same AESGCM algorithm. Maintenance burden.
**Fix**: Consolidate into single encryption module.

---

### Issue #7: Unbounded Resource History
**File**: `src/dumclaw/runtime/runtime.py:82-83,242-244`
**Severity**: MEDIUM
**Description**: Resource history list grows unbounded between status checks.
**Fix**: Implement proper bounded deque.

---

### Issue #8: No Rate Limiting on Skills
**Files**: `src/dumclaw/skills/`
**Severity**: MEDIUM
**Description**: Skills can be spammed. No cooldown, no rate limiting, no execution timeout.
**Fix**: Add rate limiter and timeout per skill.

---

### Issue #9: Permissions Checked Every Call
**File**: `src/dumclaw/skills/__init__.py:114`
**Severity**: MEDIUM
**Description**: `check_skill_permission()` called every skill execution, no caching.
**Fix**: Cache permission results with TTL.

---

### Issue #10: Config Dot Notation No Validation
**File**: `src/dumclaw/config/__init__.py:229`
**Severity**: MEDIUM
**Description**: Misspelled config keys silently return `None`. No validation.
```python
value = value.get(k)  # Returns None if missing
```
**Fix**: Add config key validation or schema.

---

### Issue #11: Classifier/Router Logic Scattered
**Files**: `src/dumclaw/brain/classifier.py`, `src/dumclaw/brain/intent_router.py`
**Severity**: MEDIUM
**Description**: Intent classification logic spread across files. `extract_intent_keywords()` in classifier, `clean_input()` in router, `requires_tools()` in both.
**Fix**: Consolidate into single brain module.

---

## Priority: LOW

### Issue #12: Empty TYPE_CHECKING Import
**File**: `src/dumclaw/brain/tool_selector.py:11`
**Severity**: LOW
```python
if TYPE_CHECKING:
    pass  # Empty - remove
```
**Fix**: Remove unused import.

---

### Issue #13: Inconsistent Error Returns
**Files**: `src/dumclaw/skills/*.py`
**Severity**: LOW
**Description**: Some skills return `SkillResult(success=False)`, others raise exceptions, others return `None`.
**Fix**: Standardize error handling pattern.

---

### Issue #14: Singleton Without Thread Safety
**Files**: `src/dumclaw/runtime/runtime.py:277`, `src/dumclaw/memory_v2/memory_manager.py:222`
**Severity**: LOW
**Description**: Global singletons could cause race conditions in multi-threaded context.
**Fix**: Add thread locking or use asyncio-safe patterns.

---

### Issue #15: Predictable Key File Path
**File**: `src/dumclaw/memory/encrypted_store.py:17`
**Severity**: LOW (Security)
**Description**: Key file path is predictable (`.dumclaw/.key`). If attacker gains directory access, they have the key.
**Fix**: Consider hardware security module or derived key.

---

## Issues Not Yet Filed (Needs Investigation)

| Issue | Location | Description |
|-------|----------|-------------|
| Duplicate imports | Multiple files | Check for unused imports |
| Magic numbers | brain/*.py | `MAX_TOOLS_PER_CALL = 5`, `confidence = 0.5` should be configurable |
| Config migration | config/__init__.py | No migration path for config version changes |
| Test coverage | tests/ | What areas lack tests? |
| CVMI integration | tools/cvmi.py | Is it actually connected or stub? |
| Wizard flow | onboarding/wizard.py | Does it work end-to-end? |

---

## Recommended Fix Order

1. **Immediate**: Issue #1 (blocking asyncio) - causes runtime crashes
2. **Immediate**: Issue #2 (no token budget) - blocks 22b local model use
3. **Soon**: Issue #3 (error handling) - stability
4. **Soon**: Issue #4 (duplicated tool selection) - maintenance
5. **Soon**: Issue #5 (memory leak) - data integrity
6. **Medium**: Issues #6-#11 - code quality
7. **Low**: Issues #12-#15 - polish

---

## Related Documentation

- Context management plan: `docs/TENEX_PATTERNS_PLAN.md`
- Skills system: `src/dumclaw/skills/`
- Brain module: `src/dumclaw/brain/`
- Memory system: `src/dumclaw/memory_v2/`
