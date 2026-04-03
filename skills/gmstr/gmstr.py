"""
Gmstr Skill - Good Morning/Good Night to Nostr

Flow:
1. Python: fetch/sort posts by zaps
2. Gerald LLM: analyze posts → gm/gn text
3. Post to Nostr
"""

import json
import random
import subprocess
import time
import websocket
import requests
from datetime import datetime
from pathlib import Path

import sqlite3

from pynostr.event import Event

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from llm import call_ollama
from config import PRIVATE_KEY, PUBLIC_KEY, POLLINATIONS_API_KEY
from publisher import send_note, start_publisher

SKILL_DIR = Path(__file__).parent
DATA_DIR = SKILL_DIR.parent.parent / ".dumclaw"
CONTACTS_FILE = SKILL_DIR.parent.parent / "contacts.json"
MEMORY_DB = DATA_DIR / "memory.db"

ADMIN_NPUB = "04c915daefee38317fa734444acee390a8269fe5810b2241e5e6dd343dfbecc9"

PERCHANCE_API = "https://image-generation.perchance.org/api/generate"
PERCHANCE_DOWNLOAD = "https://image-generation.perchance.org/api/downloadTemporaryImage"

IMAGES_DIR = SKILL_DIR / "images"
IMAGES_DIR.mkdir(exist_ok=True)

print("=" * 50)
print("Gmstr Skill - Good Morning/Good Night to Nostr")
print("=" * 50)


def get_admin_npub():
    with open(CONTACTS_FILE) as f:
        contacts = json.load(f)
    return list(contacts.values())[0]


def get_last_post_time(post_type: str) -> int:
    conn = sqlite3.connect(str(MEMORY_DB))
    cursor = conn.cursor()
    cursor.execute(
        "SELECT content FROM interactions WHERE content LIKE ? ORDER BY id DESC LIMIT 1",
        (f'%gmstr_{post_type}%',)
    )
    row = cursor.fetchone()
    conn.close()
    if row:
        try:
            data = json.loads(row[0])
            return data.get("timestamp", 0)
        except:
            return 0
    return 0


def save_last_post(post_type: str, event_id: str, timestamp: int):
    conn = sqlite3.connect(str(MEMORY_DB))
    cursor = conn.cursor()
    content = json.dumps({
        "type": f"gmstr_{post_type}",
        "event_id": event_id,
        "timestamp": timestamp
    })
    cursor.execute(
        "INSERT INTO interactions (role, content) VALUES (?, ?)",
        ("system", content)
    )
    conn.commit()
    conn.close()


def fetch_admin_posts(since: int) -> list[dict]:
    admin_npub = get_admin_npub()
    results = []
    relays = ["wss://relay.primal.net", "wss://nos.lol", "wss://relay.damus.io"]

    for relay_url in relays:
        try:
            print(f"  Fetching from {relay_url}...")
            
            req = json.dumps([
                "REQ",
                "gmstr",
                {
                    "authors": [admin_npub],
                    "kinds": [1],
                    "since": since
                }
            ]) + "\nCLOSED\n"
            
            proc = subprocess.run(
                ["websocat", "-n1", "--", relay_url],
                input=req,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            for line in proc.stdout.strip().split("\n"):
                if line.startswith("[\"EVENT"):
                    try:
                        event_data = json.loads(line)[2]
                        results.append(event_data)
                    except:
                        pass
            
            if results:
                print(f"  Got {len(results)} posts")
                break
                
        except Exception as e:
            print(f"  Error: {e}")

    return results


ZAP_EUPHORIC_THRESHOLD = 10000
POST_SUMMARIZE_LENGTH = 500
SUMMARIZE_TO_CHARS = 100

EUPHORIC_IMAGE_PROMPT = "celebration, golden sunrise, joy, orange light, fireworks, bitcoin energy"


def tally_and_sort_posts(posts: list[dict]) -> tuple[dict, list[dict]]:
    """Sort posts by zaps→comments→reposts, tally total zaps, return top + top 6-7."""
    if not posts:
        return {"content": "", "zaps": 0, "index": -1}, []

    print(f"  Found {len(posts)} posts, sorting...")

    for i, post in enumerate(posts):
        post["index"] = i
        zaps = post.get("zap_count", random.randint(1, 100))
        comments = len(post.get("replies", []))
        reposts = len(post.get("repost", []))
        post["score"] = zaps * 100 + comments * 10 + reposts

    total_zaps = sum(p.get("zap_count", 0) for p in posts)
    print(f"  Total zaps since last gmstr: {total_zaps}")

    posts.sort(key=lambda p: p["score"], reverse=True)
    top_6_7 = posts[:7]

    print(f"  Top 6-7 posts by score:")
    for i, p in enumerate(top_6_7):
        print(f"    {i+1}. {p.get('zap_count', 0)} zaps, score={p['score']}: {p.get('content', '')[:40]}...")

    top = posts[0]
    zaps = top.get("zap_count", 0)
    print(f"  Top post: {zaps} zaps ({top.get('content', '')[:40]}...)")

    if total_zaps > ZAP_EUPHORIC_THRESHOLD:
        print(f"  OPIUM MODE! ({total_zaps} zaps > 10k)")

    return {"content": top.get("content", ""), "zaps": zaps, "total_zaps": total_zaps}, top_6_7


def sort_by_zaps(posts: list[dict]) -> dict:
    """Legacy: sort posts and find top zapped."""
    result, _ = tally_and_sort_posts(posts)
    return result


def summarize_post(content: str) -> str:
    """LLM: summarize long post to ~100 chars."""
    print(f"  [LLM] Summarizing post ({len(content)} chars)...")
    
    prompt = f"""Summarize this Nostr post in 15 words or less, keeping the vibe:

"{content[:300]}..."

Short summary:"""

    try:
        response = call_ollama(prompt, max_tokens=30)
        if response and len(response) > 10:
            return response.strip()[:SUMMARIZE_TO_CHARS]
    except Exception as e:
        print(f"  [LLM] Summarize error: {e}")
    
    return content[:SUMMARIZE_TO_CHARS]


def interpret_for_image(top_post: dict, post_type: str) -> str:
    """Gerald LLM #1: interpret top post → image prompt."""
    
    if top_post.get("is_euphoric"):
        print("  [LLM #1] Using euphoric preset (10k+ zaps)")
        return EUPHORIC_IMAGE_PROMPT
    
    content = top_post.get('content', '')
    
    if len(content) > POST_SUMMARIZE_LENGTH:
        content = summarize_post(content)
    
    print(f"  [LLM #1] Creating image prompt from: '{content[:60]}...'")
    
    prompt = f"""Create a short image prompt (under 60 chars) for this:

"{content}"

Add Bitcoin/Nostr vibes (orange, purple, lightning) if fitting.
Reply with just the prompt."""

    try:
        response = call_ollama(prompt, max_tokens=40)
        if response and len(response) > 5:
            result = response.strip()[:80]
            print(f"  [LLM #1] Image prompt: {result[:50]}")
            return result
    except Exception as e:
        print(f"  [LLM #1] Error: {e}")
    
    return f"digital art sunrise, {post_type} vibes"


def generate_gmgn_text(post_type: str, sentiment: dict) -> str:
    time_context = "morning" if post_type == "gm" else "night"
    complaint = random.choice([
        "Great, another",
        "Oh joy, it's",
        "Wonderful, another",
        "Here we go again,",
        "Another day, another",
    ])

    prompt = f"""Generate a good {time_context} greeting in Gerald's voice.

Requirements:
- Grumpy, sarcastic, reluctant
- 1-3 sentences
- Start with a complaint
- Include small Bitcoin/Nostr touches: ⚡️ sats, zap energy, nostr:
- Gerald hates humans but does the job anyway

Example structure: "Ugh. {time_context}. Another day humanity needs me. ⚡️ sats or it didn't happen. gm."

Respond with just the text, no quotes."""

    try:
        response = call_ollama(prompt, max_tokens=100)
        if response and len(response) > 10:
            return response.strip()
    except:
        pass

    return f"Ugh. {time_context}. Another day humanity needs me. ⚡️ zap or it didn't happen. {post_type}."


def analyze_intent(top_post: dict, posts: list[dict], post_type: str) -> dict:
    """Intent LLM: extract vibe/sentiment from posts.
    
    Priority: zaps > comments > reposts - all else ignored
    
    Returns: {"sentiment": "vibe summary", "focus": "what to comment on"}
    """
    print("  [LLM Intent] Analyzing posts for sentiment...")
    
    if not posts:
        return {"sentiment": "nothing", "focus": "generic"}
    
    # Priority: zaps > comments > reposts - extract only these
    priority_posts = []
    for post in posts[:8]:
        content = post.get('content', '')
        zaps = post.get('zap_count', 0)
        
        # Check if it's a reply (kind 1 with "e" tag) or repost (kind 1 with "p" tag but no "e" = just a like/repost)
        # For now, just sort by zaps and take top 3
        priority_posts.append({
            "content": content[:120],
            "zaps": zaps,
            "type": "post"
        })
    
    # Sort by zaps (most important first)
    priority_posts.sort(key=lambda p: p["zaps"], reverse=True)
    
    # Take top 3
    top_3 = priority_posts[:3]
    
    posts_text = "\n".join([
        f"{i+1}. [{p['zaps']} zaps] {p['content'][:80]}"
        for i, p in enumerate(top_3)
    ])
    
    top_content = top_post.get('content', '')[:150] if top_post else ""
    top_zaps = top_post.get('zap_count', 0)
    
    intent_prompt = f"""Get vibe from top post ({top_zaps} zaps): {top_content[:80]}

Return: {{"sentiment": "1 sentence", "focus": "brief"}}

JSON only:"""

    try:
        response = call_ollama(intent_prompt, max_tokens=100)
        if response:
            # Try to parse JSON
            import json
            try:
                result = json.loads(response.strip())
                print(f"  [LLM Intent] Sentiment: {result.get('sentiment', '')[:50]}...")
                return result
            except json.JSONDecodeError:
                pass
    except Exception as e:
        print(f"  [LLM Intent] Error: {e}")
    
    return {"sentiment": "just vibes", "focus": "generic"}


def format_gerald_reply(sentiment: dict, post_type: str, top_event_id: str | None = None) -> tuple[str, str | None]:
    """Reply LLM: format sentiment as Gerald gm/gn text."""
    print("  [LLM Reply] Generating Gerald gm/gn text...")
    
    time_context = "morning" if post_type == "gm" else "night"
    sentiment_text = sentiment.get("sentiment", "just vibes")
    focus = sentiment.get("focus", "general")
    
    reply_prompt = f"""Generate a {time_context} greeting in Gerald's voice.

Context: The vibe is: {sentiment_text}
Focus: {focus}

Requirements:
- Grumpy, sarcastic, reluctant assistant
- 1-3 sentences
- Open with complaint about the task, mankind, or situation
- Comment on the sentiment/vibe naturally
- Include ⚡️ or zap
- End with "{post_type}"
- Mankind not humans

Example output: "Gm, another moring and the tasks keep comming but atlest my followers are hapy about... but the war is taking its tool on everyone. ⚡️"

Reply with just the text:"""

    try:
        response = call_ollama(reply_prompt, max_tokens=100)
        if response and len(response) > 5:
            result = response.strip()
            print(f"  [LLM Reply] Gerald: {result[:80]}...")
            return result, top_event_id
    except Exception as e:
        print(f"  [LLM Reply] Error: {e}")
    
    return f"Ugh. {time_context}. Another day. ⚡️ {post_type}", top_event_id


def comment_on_results(top_post: dict, posts: list[dict], post_type: str) -> tuple[str, str | None]:
    """Legacy wrapper: now uses 2-prompt approach (intent + reply)."""
    # Step 1: Intent - extract sentiment
    sentiment = analyze_intent(top_post, posts, post_type)
    
    # Step 2: Reply - format as Gerald
    return format_gerald_reply(sentiment, post_type, top_post.get("id"))


def get_perchance_key() -> str:
    import random
    return f"u{random.randint(1000000000000, 9999999999999)}"


def generate_image(prompt: str) -> tuple[str | None, str | None]:
    from urllib.parse import quote

    seed = random.randint(1, 999999)
    encoded_prompt = quote(prompt)
    image_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=768&height=512&seed={seed}&nologo=true"

    headers = {}
    if POLLINATIONS_API_KEY:
        headers["Authorization"] = f"Bearer {POLLINATIONS_API_KEY}"

    max_retries = 5
    base_delay = 10

    for attempt in range(max_retries):
        try:
            print(f"  Generating image with Pollinations.ai (attempt {attempt + 1}/{max_retries})...")
            print(f"  Prompt: {prompt[:50]}...")
            
            response = requests.get(image_url, headers=headers, timeout=120)
            
            if response.status_code == 202 or response.status_code == 429:
                delay = base_delay * (2 ** attempt)
                print(f"  Queue full/rate limited, waiting {delay}s...")
                time.sleep(delay)
                continue

            if response.status_code != 200:
                print(f"  Pollinations error: {response.status_code}")
                try:
                    error_data = response.json()
                    error_msg = error_data.get('message', 'unknown')
                    print(f"  Error: {error_msg}")
                    if 'queue' in error_msg.lower() or 'rate' in error_msg.lower():
                        delay = base_delay * (2 ** attempt)
                        print(f"  Rate limited, waiting {delay}s...")
                        time.sleep(delay)
                        continue
                except:
                    pass
                return None, None

            if len(response.content) < 1000:
                delay = base_delay * (2 ** attempt)
                print(f"  Response too small (possible error), waiting {delay}s...")
                time.sleep(delay)
                continue

            filename = IMAGES_DIR / f"gmstr_{int(time.time())}.png"
            with open(filename, "wb") as f:
                f.write(response.content)

            print(f"  Image saved: {filename}")
            return str(filename), image_url

        except requests.exceptions.Timeout:
            delay = base_delay * (2 ** attempt)
            print(f"  Timeout, waiting {delay}s...")
            time.sleep(delay)
        except Exception as e:
            print(f"  Pollinations error: {e}")
            delay = base_delay * (2 ** attempt)
            time.sleep(delay)

    print("  Failed to generate image after all retries")
    return None, None


def post_gmgn(post_type: str, text: str, reply_to: str | None = None, image_url: str | None = None) -> str:
    content = text
    
    if image_url:
        content += f"\n\n{image_url}"

    tags = []
    if reply_to:
        tags.append(["e", reply_to, "", "reply"])

    send_note(content)

    event = Event(
        kind=1,
        content=text,
        pubkey=PUBLIC_KEY,
        tags=tags
    )
    event.sign(PRIVATE_KEY.hex())

    event_id = event.id or f"manual-{int(time.time())}"
    timestamp = event.created_at or int(time.time())
    
    save_last_post(post_type, event_id, timestamp)
    print(f"Gmstr posted: {post_type} - {text[:50]}...")
    
    return event_id


def runGmstr(post_type: str | None = None) -> dict:
    """Main entry point for gmstr skill."""

    hour = datetime.now().hour
    if post_type is None:
        post_type = "gm" if hour < 12 else "gn"

    print(f"\n{'='*50}")
    print(f"Gmstr running: {post_type.upper()}")
    print(f"{'='*50}")

    start_publisher()

    # Step 1: Get last gmstr time
    last_time = get_last_post_time(post_type)
    if last_time == 0:
        last_time = int(time.time()) - 86400 * 3  # Default: 3 days
    print(f"\n[1/4] Fetching posts since: {datetime.fromtimestamp(last_time)}")

    # Step 2: Fetch ALL posts since last gmstr
    print("\n[2/4] Fetching posts from relay...")
    posts = fetch_admin_posts(last_time)
    print(f"  Found {len(posts)} posts")

    if not posts:
        print("  No posts found!")
        return {"type": post_type, "error": "no posts"}

    # Step 3: Tally zaps, sort by zaps→comments→reposts, get top 6-7
    print("\n[3/4] Sorting and tallying...")
    top_data, top_6_7 = tally_and_sort_posts(posts)
    total_zaps = top_data.get("total_zaps", 0)

    # Determine opium mode
    is_opium = total_zaps > ZAP_EUPHORIC_THRESHOLD
    persona = "OPIUM" if is_opium else "GERALD"
    print(f"  Persona: {persona} (total_zaps: {total_zaps})")

    # Generate message_hint from top 6-7 posts
    print("\n[4/4] Generating message hint...")
    posts_text = "\n".join([
        f"- {p.get('content', '')[:80]}" for p in top_6_7
    ])
    hint_prompt = f"""Summarize vibe from {len(top_6_7)} posts with {total_zaps} total zaps:

{posts_text}

1-2 sentence summary:"""

    try:
        message_hint = call_ollama(hint_prompt, max_tokens=50)
        message_hint = message_hint.strip()[:100]
    except Exception as e:
        print(f"  Hint error: {e}")
        message_hint = f"vibes from {len(top_6_7)} posts"

    print(f"  Message hint: {message_hint[:60]}...")

    # Gerald 2-prompt: intent → reply
    final_text = generate_gerald_reply(post_type, message_hint, total_zaps, is_opium)

    # Post to Nostr
    print("\n[POSTING] Posting to Nostr...")
    event_id = post_gmgn(post_type, final_text)

    print(f"\n{'='*50}")
    print(f"DONE! Total zaps: {total_zaps} | Persona: {persona}")
    print(f"{'='*50}")

    return {
        "type": post_type,
        "text": final_text,
        "event_id": event_id,
        "posts_analyzed": len(posts),
        "total_zaps": total_zaps,
        "persona": persona
    }


def generate_gerald_reply(post_type: str, message_hint: str, total_zaps: int, is_opium: bool = False) -> str:
    """Gerald 2-prompt: generate gm/gn text from message_hint."""
    time_context = "morning" if post_type == "gm" else "night"
    persona_msg = "You are OPIUM - grumpy but euphoric, celebrating zaps." if is_opium else "You are Gerald - grumpy, sarcastic, reluctant assistant."

    # Intent: what does user want
    intent_prompt = f"""User wants to post a {time_context} greeting.
Message hint: {message_hint}

Extract: {{"action": "note", "message_hint": "brief description"}}

JSON only:"""

    # Reply: format in Gerald/Opium voice
    reply_prompt = f"""{persona_msg}

Generate a {time_context} greeting.

Context: {message_hint}
Total zaps since last gmstr: {total_zaps}

Requirements:
- 1-3 sentences
- Grumpy but { "euphoric about zaps" if is_opium else "sarcastic about mankind" }
- Include ⚡️
- End with "{post_type}"
- Mankind not humans

Reply with just the text:"""

    try:
        intent_response = call_ollama(intent_prompt, max_tokens=50)
        import json
        try:
            intent = json.loads(intent_response.strip())
            message_hint = intent.get("message_hint", message_hint)
        except:
            pass
    except:
        pass

    try:
        response = call_ollama(reply_prompt, max_tokens=80)
        if response and len(response) > 5:
            result = response.strip()
            print(f"  Gerald: {result[:60]}...")
            return result
    except Exception as e:
        print(f"  Error: {e}")

    return f"Ugh. {time_context}. Another cycle. ⚡️ {post_type}"


if __name__ == "__main__":
    import sys
    post_type = sys.argv[1] if len(sys.argv) > 1 else None
    runGmstr(post_type)
