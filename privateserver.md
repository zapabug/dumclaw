# Private Server Architecture - Nostr-Native AI Infrastructure

> **Goal**: Off-grid, private LLM server accessible from mobile with no public HTTP, no Cloudflare/ngrok, completely sovereign.

---

## Overview

```
Mobile Nostr Client (npub)
       ↓ (signed DM / events)
  strfry (private relay on server)
       ↓ (listener.py)
       ↓ (llm.py)
  Process prompt/file
       ↓
  Response via DM or event chunks back to mobile
```

---

## Constraints

| Constraint | Solution |
|------------|----------|
| Mobile cannot reach `127.0.0.1` on server | Nostr-native communication only |
| No public HTTP endpoints | All via Nostr relays |
| Only allowed npubs can interact | npub allowlist in strfry policy.py + listener.py |
| Files can be large | Hybrid approach: small in DMs, large via Blossom + hash |

---

## Architecture Layers

### Layer 1: Text Communication (Working ✅)

```
Mobile → DM (kind 4 / kind 1059) → strfry → listener.py → llm.py → response DM
```

- **Current state**: Working
- **Flow**: Text-based prompts and responses via Nostr DMs

### Layer 2: Small Files in DM (<64KB) (Phase 1)

```
Mobile → DM with base64 file → strfry → listener.py → llm.py → response
```

- **Size limit**: ~64KB per DM (practical limit, leaves room for overhead)
- **Implementation**: Detect base64 in DM content, decode, process

### Layer 3: Large Files via Blossom + Hash (Phase 2)

```
Mobile → uploads to Blossom → gets hash → sends DM with hash → Gerald fetches → responds
```

- **Blossom**: Runs locally on `127.0.0.1:3000` (private)
- **Upload**: Mobile uploads to any Blossom (or your public one), gets hash
- **Reference**: Send DM with `sha256:<hash>` to Gerald
- **Fetch**: Gerald fetches from local Blossom or remote Blossom URL

### Layer 4: Chunked Events for Large Files (Phase 3)

```
Mobile → chunked events (kind 30024) → strfry → reconstruct → llm.py → respond
```

- **For files too large for Blossom upload**
- **Split into 50KB chunks** in signed Nostr events
- **Server reconstructs** from chunks

---

## File Transport Options

| Option | Description | Size Limit | Complexity |
|--------|-------------|------------|------------|
| **A. Base64 in DM** | Embed file directly in DM | ~64KB | Low |
| **B. Chunked events** | Split file into multiple signed events | Unlimited | High |
| **C. Blossom + hash** | Upload to Blossom, send hash in DM | Unlimited | Medium |
| **D. Out-of-band** | LAN/Wi-Fi transfer | Unlimited | Low |

**Recommended**: A + C for MVP (small files direct, large via Blossom)

---

## Event Kinds Protocol

### Existing (for text DMs)

| Kind | Description | Current |
|------|-------------|---------|
| 4 | Encrypted DM (NIP-04) | ✅ Working |
| 1059 | Gift wrap (NIP-17) | ✅ Working |
| 1 | Text note | ✅ For responses |

### New (for file transport)

| Kind | Description | Purpose |
|------|-------------|---------|
| 30024 | File chunk | Chunked large file transfer |
| 30025 | File metadata | Hash reference, name, size |
| 30026 | File request | Request file from server |

### Tag Schema

```
# For chunks (kind 30024)
["file-id", "<uuid>"]          # Unique file identifier
["chunk", "1/5"]               # Chunk number / total
["x", "<sha256>"]              # SHA-256 hash of full file

# For metadata (kind 30025)
["x", "<sha256>"]              # File hash
["name", "photo.jpg"]          # Original filename
["m", "image/jpeg"]            # MIME type
["size", "1234567"]            # Size in bytes

# For request (kind 30026)
["x", "<sha256>"]              # Request specific file
["e", "<event-id>"]            # Reference original request
```

---

## Implementation Plan

### Phase 1: Small Files in DM (Priority: HIGH)

**Goal**: Add base64 file detection and processing in DMs

**Changes:**

| File | Change |
|------|--------|
| `listener.py` | Detect base64 image in DM content |
| `llm.py` | Add image processing capability |
| `config.py` | Add `ALLOWED_MIME_TYPES` for validation |

**DM Content Detection:**

```python
def is_base64_file(content: str) -> bool:
    """Check if DM content is a base64 encoded file."""
    if not content.startswith("data:"):
        return False
    # Parse data URL: data:image/jpeg;base64,...

def process_dm_with_file(sender_pubkey, content):
    """Handle DM that contains a file."""
    if is_base64_file(content):
        # Decode base64
        # Determine file type from data URL
        # Pass to LLM
```

**Supported Formats:**
- Images: jpeg, png, gif, webp
- Text: txt, md, json
- Documents: pdf (if small)

---

### Phase 2: Blossom + Hash Reference (Priority: MEDIUM)

**Goal**: Gerald can fetch files from Blossom via hash reference

**Changes:**

| File | Change |
|------|--------|
| `llm.py` | Detect `sha256:` pattern in user message |
| `llm.py` | Add `fetch_from_blossom(hash)` function |
| `config.py` | Add `BLOSSOM_URL` env var |

**Flow:**

```
User DM: "check this file: sha256:abc123..."
   ↓
llm.py detects sha256: prefix
   ↓
fetch_from_blossom("abc123") → returns file data
   ↓
Process with LLM, respond via DM
```

**Blossom Fetch:**

```python
import httpx

async def fetch_from_blossom(sha256: str, blossom_url: str = None) -> bytes | None:
    """Fetch file from Blossom server by SHA-256 hash."""
    url = f"{blossom_url or BLOSSOM_URL}/{sha256}"
    async with httpx.AsyncClient() as client:
        response = await client.get(url)
        if response.status_code == 200:
            return response.content
        return None
```

---

### Phase 3: Chunked Events for Large Files (Priority: LOW)

**Goal**: Handle files too large for DM or Blossom

**Changes:**

| File | Change |
|------|--------|
| `listener.py` | Add chunk collector for kind 30024 |
| `chunk_receiver.py` | New: handle chunk reassembly |
| `llm.py` | Process reconstructed files |

**Chunk Collection:**

```python
# listener.py - handle file chunk events
chunks_db = {}  # file_id -> {chunk_num: data}

def handle_file_chunk(event):
    file_id = event.tags.get("file-id")
    chunk_num = event.tags.get("chunk", "1/1").split("/")[0]
    content = event.content  # base64 chunk
    
    if file_id not in chunks_db:
        chunks_db[file_id] = {}
    
    chunks_db[file_id][chunk_num] = base64.b64decode(content)
    
    # Check if all chunks received
    if all_chunks_received(file_id):
        return reconstruct_file(file_id)
```

---

## Security Model

### Authentication Layers

| Layer | Mechanism | Where |
|-------|------------|-------|
| **Relay** | strfry policy.py - npub allowlist | strfry |
| **Listener** | ALLOWED_PUBKEYS in listener.py | listener.py |
| **Files** | NIP-98 (Blossom) / NIP-04 (DM) | Per endpoint |

### Encryption

| Content Type | Encryption |
|--------------|-------------|
| Text DMs | NIP-04 / NIP-17 (already implemented) |
| File chunks | Optional: encrypt with recipient npub |
| Blossom uploads | NIP-98 (Nostr-signed auth) |

### Allowlist

```python
# config.py
ALLOWED_PUBKEYS = {
    "d83b5ef189df7e884627294b752969547814c3cfe38995cf207c040e03bbe7a4",  # You
    # Add other allowed users here
}
```

---

## Gerald + Blossom Integration

### Current Blossom Config (Private)

```yaml
# /home/tugajoe/blossom/config.yml
port: 3000
host: 127.0.0.1  # Private - no public HTTP

storage:
  backend: local
  local:
    dir: /home/tugajoe/blossom/blobs

upload:
  requireAuth: true
  requirePubkeyInRule: true  # Only you can upload
```

### Gerald Access to Blossom

**For Gerald to fetch files:**

```python
# llm.py additions
import httpx

BLOSSOM_URL = os.environ.get("BLOSSOM_URL", "http://127.0.0.1:3000")

async def fetch_blossom_file(sha256: str) -> bytes | None:
    """Fetch file from local Blossom by hash."""
    url = f"{BLOSSOM_URL}/{sha256}"
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, timeout=30.0)
            if response.status_code == 200:
                return response.content
        except Exception as e:
            print(f"Blossom fetch failed: {e}")
    return None
```

**For Gerald to upload files:**

```python
# Upload to Blossom with NIP-98 auth
async def upload_to_blossom(file_data: bytes, mime_type: str) -> str | None:
    """Upload file to Blossom, returns SHA-256 hash."""
    # Sign NIP-98 event (kind 24242)
    # PUT to /upload with Authorization header
    pass
```

---

## Mobile Client Considerations

### Current Clients

| Client | DM Base64 | Chunked Events | Custom Kinds |
|--------|-----------|----------------|--------------|
| Damus | ✅ | ❌ | ❌ |
| Primal | ✅ | ❌ | ❌ |
| Amethyst | ✅ | ❌ | ❌ |
| nostr-dev-kit | ✅ | ✅ | ✅ |

### Workaround for MVP

Since most clients don't support custom event kinds:

1. **Base64 in DMs**: Works with all clients (kind 4 / 1059)
2. **Blossom + hash**: User uploads to any Blossom via client settings, sends hash in DM

### Custom Client (Future)

For full chunked support, would need a custom client that:
- Sends kind 30024 events for large files
- Reconstructs chunks on server side

---

## Testing Plan

### Phase 1 Tests

```bash
# Test 1: Text DM (already working)
# Send DM to Gerald, get text response

# Test 2: Base64 image in DM
# Send DM with: data:image/jpeg;base64,/9j/4AAQ...

# Test 3: Blossom hash reference
# Upload image to Blossom, send DM: "file: sha256:abc123"
```

### Phase 2 Tests

```bash
# Test 4: Large file via chunks
# Send 5 chunk events, verify reconstruction

# Test 5: Gerald forwards file to other user
# User A sends file to Gerald, Gerald forwards to User B
```

---

## File Structure

```
/home/tugajoe/develop/dumclaw/
├── listener.py              # Enhanced: base64 file detection
├── llm.py                   # Enhanced: Blossom fetch, image processing
├── config.py                # Enhanced: Blossom settings
├── publisher.py             # For sending files via DM
├── chunk_receiver.py        # New: chunk collection (Phase 3)
├── strfry_monitor.py         # Auto-restart strfry + listener
├── start_dumclaw.sh          # Orchestrator
│
├── skills/gmstr/            # GMSTR skill (no changes)
│
├── privateserver.md          # This document
│
└── venv/                    # Python virtual environment
```

---

## Next Steps

| Priority | Task | Status |
|----------|------|--------|
| HIGH | Phase 1: Base64 file detection in DMs | IN PROGRESS |
| MEDIUM | Phase 2: Blossom hash reference fetch | TODO |
| LOW | Phase 3: Chunked events for large files | TODO |

---

## Summary

This architecture provides:

- ✅ **Full sovereignty**: No public HTTP, no tunnels
- ✅ **Identity-gated**: Only allowed npubs can interact
- ✅ **Event-driven**: All communication via Nostr
- ✅ **Hybrid file handling**: Small in DMs, large via Blossom
- ✅ **Encryption**: NIP-04/NIP-17 for DMs, NIP-98 for Blossom

The AI node is not a server — it's a Nostr participant.