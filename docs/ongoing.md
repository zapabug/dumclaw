# Dumclaw Gerald Branch - Ongoing Tasks

> **Purpose**: Job tracking for things implemented but NOT YET TESTED BY USER
> **Branch**: gerald (DUM tier - old computer doing smart things via Nostr)
> **Goal**: MVP testing for "Dumclaw for anyone" - runs on old devices, Pi 8GB, minimal resources

---

## MVP Test Plan (Dumclaw for Anyone)

### Phase 1: Resource Test

| Test | How | Expected |
|------|-----|----------|
| RAM usage (idle) | `free -h` | <500MB |
| RAM usage (350m active) | During LLM call | ~1.3GB |
| CPU usage | `top` during inference | Spikes only when LLM runs |
| Laptop slowdown | Subjective | Should be usable |

### Phase 2: Functionality Test

| Test | How | Expected |
|------|-----|----------|
| DM → Gerald → Reply | Send DM via public relay | Reply received |
| Bridge syncing | `tail logs/bridge.log` | Events being republished |
| Start/stop scripts | Run `bash start/stop_dumclaw.sh` | Clean start/stop |

### Phase 3: Connectivity Test

| Test | How | Expected |
|------|-----|----------|
| Blossom via Tor | Access .onion via Tor browser | Upload/download works |
| .onion address | From mobile/Tor browser | Accessible |

### Phase 4: Documentation

- [ ] Quick start guide for "anyone"
- [ ] Minimum hardware requirements
- [ ] Troubleshooting guide

---

## MVP Requirements (Dumclaw for Anyone)

### Hardware Minimum

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| RAM | 2GB | 8GB (Pi) |
| Storage | SD card + USB for Blossom | 1TB HDD |
| OS | Raspberry Pi OS / Debian | Latest |

### Module Requirements

| Module | Required | Notes |
|--------|----------|-------|
| strfry | Yes | Local Nostr relay |
| bridge.py | Yes | Syncs from public relay |
| listener.py | Yes | Gerald DM processor |
| Blossom | Optional | File storage |
| Ollama | Optional | LLM inference |
| Tor | Optional | Mobile access |

---

## Next Phases (Planned)

### Phase 2: Blossom Hash Reference Fetch
- Detect `sha256:` patterns in user messages
- Add fetch_from_blossom() in llm.py

### Phase 3: Chunked Events for Large Files
- Handle kind 30024 file chunks
- Implement chunk reassembly

---

## Testing Checklist

- [x] Send text DM → Gerald responds
- [x] Send DM with base64 image → Gerald sees file
- [x] GMSTR cron runs → posts to Nostr
- [x] strfry_monitor keeps things alive

---

## Key Changes This Branch

| Change | File | Status |
|--------|------|--------|
| Base64 file detection | listener.py:105 | Implemented |
| NIP-44 (was NIP-04) | listener.py:360 | Done |
| Privateserver doc | privateserver.md | Done |
| SQLite thread safety | listener.py:71 | Fixed |
| Debug logging | strfry_monitor.py | Done |
| PRUNE column fix | seen_events.db | FIXED |
| GMSTR new flow | gmstr.py | DONE |
| - Fetch ALL since last gmstr | gmstr.py:104 | Done |
| - Sort zaps→comments→reposts | gmstr.py:159 | Done |
| - Tally total zaps | gmstr.py:159 | Done |
| - Top 6-7 posts | gmstr.py:159 | Done |
| - Opium if >10k zaps | gmstr.py:166 | Done |
| - message_hint + Gerald 2-prompt | gmstr.py:545 | Done |
| Bridge to start_dumclaw.sh | start_dumclaw.sh | DONE |
| Tor + Blossom .onion | torrc | DONE |
| Blossom .onion address | tv3zm4ajxj2ag42qxgslyiwpcr5jmjit56wslo5w7es5juyvaqigsxid.onion | ACTIVE |