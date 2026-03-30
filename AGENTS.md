# Dumclaw Agent Reference

> Read `docs/WHY_DUMCLAW.md` first for project philosophy.
> Read `docs/planning.md` for current priorities.

## Documentation Files

| File | Purpose |
|------|---------|
| `docs/ongoing.md` | Current implementation plan |
| `docs/build.md` | Current implementation truth |
| `docs/planning.md` | What's working, what's next |
| `docs/WHY_DUMCLAW.md` | Philosophy: "LLM is interface, memory is intelligence" |
| `VISION.md` | Gerald as a portable identity |

## Philosophy (Updated)

**Old: "LLM is dumb and limited"** - Outdated, GPT-3 era thinking.

**New: "LLM is interface. Memory is intelligence."**

Modern models (granite4, qwen2.5, llama3.1) have native tool calling. The priority is memory retrieval, not skill routing.

## Priority

1. **Memory retrieval** - Given a query, find relevant memories
2. **Memory injection** - Include memories in LLM context
3. **Portable identity** - Export/import ~/.dumclaw/

## Quick Commands

```bash
# Web UI
python -m dumclaw.main web

# Start agent
python -m dumclaw.main start

# Lint
ruff check src/

# Type check
mypy src/dumclaw/

# Tests
pytest tests/
```

## Key Files

- Agent: `src/dumclaw/runtime/agent.py`
- LLM: `src/dumclaw/llm/ollama.py`
- Memory: `src/dumclaw/memory/database.py`
- Config: `src/dumclaw/config/__init__.py`
- Web UI: `src/dumclaw/ui/web.py`

## Code Style

- Ruff: line-length 100, rules: E, F, W, I, N, UP, B, C4
- MyPy: strict mode, Python 3.11
- Single quotes, f-strings, 4-space indent
- Type hints required
- Imports: stdlib → third-party → local
