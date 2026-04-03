# Dumclaw Gerald Branch - Ongoing Tasks

> **Purpose**: Job tracking for things implemented but NOT YET TESTED BY USER
> **Branch**: gerald (DUM tier - old computer doing smart things via Nostr)

---

## Implemented (Waiting for User Testing)

### Phase 1: Base64 File Detection
- [x] listener.py: extract_base64_file() detects `data:` URLs in DMs
- [x] llm.py: gerald_reply() handles file_data context
- [x] 64KB size limit enforced
- **Status**: DONE

### NIP-44 Migration
- [x] listener.py: handle_nip04 → handle_nip44
- [x] privateserver.md: NIP-04 → NIP-44
- [x] AGENTS.md: NIP-04 → NIP-44
- [x] nip44.py: Comment updated
- **Status**: DONE

### Private Server Architecture
- [x] privateserver.md: Full architecture doc created
- [x] Blossom server: Running at 127.0.0.1:3000
- [x] strfry: Private (127.0.0.1)
- [x] listener.py: SQLite PRUNE thread safety fix
- [x] strfry_monitor.py: Debug logging added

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