---
name: gmstr
description: Post good morning or good night to Nostr with AI-generated image. Uses admin_npub's most zapped post as sentiment source. Triggered automatically at 9 AM (gm) and 9 PM (gn), or manually with "do gm" / "do gn".
---

# Gmstr Skill

## Purpose
Generate and post daily gm/gn greetings to Nostr with AI-generated images.
Uses admin_npub's most zapped post since last gm/gn as sentiment source.

## Flow
1. Get timestamp of last gm/gn post from memory
2. Fetch admin_npub's posts since then from relay
3. Find most zapped post (primary sentiment)
4. LLM generates image prompt from post content + Bitcoin/Nostr touches
5. Perchance API generates image
6. Post to Nostr with Gerald's persona comment + image

## Data Sources
- admin_npub: First contact in contacts.json (ODELL)
- Relay: wss://relay.snort.social
- Image: https://perchance.org/ai-text-to-image-generator

## Output
- Kind 1 note with:
  - Gerald persona complaint first
  - gm/gn greeting
  - Image URL
  - Small Bitcoin/Nostr Easter eggs (sats, zap, nostr:)

## Schedule
- gm: 9:00 AM local time
- gn: 21:00 (9 PM) local time
