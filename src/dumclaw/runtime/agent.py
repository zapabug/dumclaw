"""
Dumclaw v2 - Agent Runtime (Gerald)
Main agent loop with Nostr integration
"""

import asyncio
import time
import threading
import signal
import sys
import json
from pathlib import Path
from typing import Optional

from dumclaw.config import Config

BOLD = "\033[1m"
RESET = "\033[0m"


class DumclawAgent:
    """Main Dumclaw agent runtime."""
    
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config.load()
        self.running = False
        self.threads = []
        self.nostr_client = None
        self.nip46_signer = None
        self.listener_task = None
        self.llm_client = None
        self.memory = None
        self.embedder = None
        self.conversation_history = []
        
        # Register signal handlers
        signal.signal(signal.SIGINT, self._handle_shutdown)
        signal.signal(signal.SIGTERM, self._handle_shutdown)
        
        # Initialize components
        self._init_llm()
        self._init_memory()
        self._init_nostr()
    
    def _init_llm(self):
        """Initialize LLM client."""
        try:
            from dumclaw.llm.ollama import OllamaClient
            
            model = self.config.get("llm.model", "qwen2:1.5b")
            self.llm_client = OllamaClient()
            
            if self.llm_client.is_model_available(model):
                print(f"{BOLD}[LLM]{RESET} Using model: {model}")
            else:
                print(f"{BOLD}[LLM]{RESET} Warning: Model '{model}' not found")
                print(f"{BOLD}[LLM]{RESET} Available: {[m['name'] for m in self.llm_client.list_models()]}")
        except Exception as e:
            print(f"{BOLD}[LLM]{RESET} Failed to initialize: {e}")
    
    def _init_memory(self):
        """Initialize memory system."""
        try:
            from dumclaw.memory import MemoryDB, get_embedder
            
            self.memory = MemoryDB()
            self.embedder = get_embedder()
            
            if self.embedder.is_available():
                print(f"{BOLD}[Memory]{RESET} Enabled (embedder ready)")
            else:
                print(f"{BOLD}[Memory]{RESET} Enabled (Ollama embedding not available)")
        except Exception as e:
            print(f"{BOLD}[Memory]{RESET} Failed to initialize: {e}")
            self.memory = None
    
    def _init_nostr(self):
        """Initialize Nostr client based on signing mode."""
        try:
            from dumclaw.network.nostr_client import NostrClient, SigningMode
            from dumclaw.network.nip46 import Nip46Signer
            
            signing_mode = self.config.get("signing.mode", "bot_keys")
            
            if signing_mode == "nip46":
                # Load saved NIP-46 connection
                state_file = self.config.get("signing.nip46_state", "nip46_state.json")
                if Path(state_file).exists():
                    self.nip46_signer = Nip46Signer.load(state_file)
                    print(f"{BOLD}[Agent]{RESET} Loaded NIP-46 connection")
                    print(f"{BOLD}[Agent]{RESET} User pubkey: {self.nip46_signer.user_pubkey[:20]}...")
                else:
                    print(f"{BOLD}[Agent]{RESET} Warning: NIP-46 mode but no saved connection")
                    print(f"{BOLD}[Agent]{RESET} Run 'dumclaw signer connect' first")
                
                self.nostr_client = NostrClient(signing_mode=SigningMode.NIP46)
            else:
                # Bot keys mode
                self.nostr_client = NostrClient(signing_mode=SigningMode.BOT_KEYS)
                
                # Load keys if we have nsec
                nsec = self.config.get("agent.nsec")
                if nsec:
                    npub = self.nostr_client.load_keys(nsec)
                    self.config.set("agent.npub", npub)
                    print(f"{BOLD}[Agent]{RESET} Loaded Nostr keys: {npub[:20]}...")
                else:
                    # Generate new keys
                    npub, nsec = self.nostr_client.generate_keys()
                    self.config.set("agent.npub", npub)
                    self.config.set("agent.nsec", nsec)
                    self.config.save()
                    print(f"{BOLD}[Agent]{RESET} Generated new Nostr keys:")
                    print(f"         npub: {npub}")
                    print(f"         nsec: {nsec[:20]}...{nsec[-4:]}")
                
        except ImportError:
            print(f"{BOLD}[Agent]{RESET} Warning: nostr-sdk not installed")
            print(f"         Run: pip install nostr-sdk")
        except Exception as e:
            print(f"{BOLD}[Agent]{RESET} Nostr init error: {e}")
    
    async def send_dm(self, recipient: str, content: str, reply_to: str = None) -> bool:
        """Send a DM via Nostr using NIP-17 gift wrap."""
        if not self.nostr_client:
            print(f"{BOLD}[Agent]{RESET} Nostr client not initialized")
            return False
        
        try:
            relay = self.config.get("network.relay")
            
            # Use NIP-17 gift wrap for all DMs
            gift_wrap = await self.nostr_client.create_gift_wrap(recipient, content, reply_to)
            success = await self.nostr_client.publish_gift_wrap(gift_wrap, relay)
            
            if success:
                print(f"{BOLD}[GiftWrap]{RESET} Sent to {recipient[:16]}...")
            
            return success
        except Exception as e:
            print(f"{BOLD}[Agent]{RESET} DM send error: {e}")
            return False
    
    def send_dm_sync(self, recipient: str, content: str) -> bool:
        """Synchronous DM send."""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(self.send_dm(recipient, content))
        finally:
            loop.close()
    
    async def listen_for_messages(self):
        """Listen for incoming messages via Nostr."""
        import websockets
        from nostr_sdk import nip44_decrypt
        
        relays = self.config.get("network.relays", "wss://relay.primal.net,wss://relay.snort.social").split(",")
        
        if self.nip46_signer:
            npub = self.nip46_signer.user_pubkey
        else:
            npub = self.nostr_client.get_npub()
        
        print(f"{BOLD}[Listener]{RESET} Listening on {len(relays)} relays...")
        
        async def listen_on_relay(relay: str):
            try:
                async with websockets.connect(relay.strip(), ping_interval=None) as ws:
                    await ws.send(json.dumps([
                        "REQ", "dumclaw",
                        {
                            "kinds": [4, 1059],  # DMs and gift wraps
                            "#p": [npub],
                            "limit": 10
                        }
                    ]))
                    
                    print(f"{BOLD}[Listener]{RESET} Connected to {relay.strip()}")
                    
                    async for msg in ws:
                        data = json.loads(msg)
                        if data[0] == "EVENT":
                            await self._handle_event(data[2])
                        elif data[0] == "EOSE":
                            pass  # End of stored events
                            
            except Exception as e:
                print(f"{BOLD}[Listener]{RESET} Error on {relay}: {e}")
        
        # Listen on all relays
        tasks = [asyncio.create_task(listen_on_relay(r)) for r in relays]
        await asyncio.gather(*tasks)
    
    async def _handle_event(self, event: dict):
        """Handle incoming Nostr event."""
        kind = event.get("kind")
        sender = event.get("pubkey")
        
        if kind == 4:  # DM
            await self._handle_dm(event, sender)
        elif kind == 1059:  # Gift wrap
            await self._handle_giftwrap(event, sender)
    
    async def _handle_dm(self, event: dict, sender: str):
        """Handle incoming DM (kind:4 - deprecated fallback)."""
        # Kind:4 is deprecated - redirect to gift wraps
        # Just log that we received it but don't process
        print(f"\n{BOLD}[DM]{RESET} From: {sender[:16]}... (deprecated)")
        print(f"{BOLD}[DM]{RESET} Please use NIP-17 gift wraps instead")
    
    async def _handle_giftwrap(self, event: dict, sender: str):
        """Handle incoming gift wrap (NIP-17)."""
        from dumclaw.network.giftwrap import GiftWrapHandler
        
        # Get our private key
        privkey = self._get_private_key()
        if not privkey:
            print(f"{BOLD}[GiftWrap]{RESET} No private key to unwrap")
            return
        
        handler = GiftWrapHandler(privkey)
        gift_wrap_data = {
            "content": event.get("content", ""),
            "pubkey": event.get("pubkey", ""),
            "kind": event.get("kind", 1059),
            "tags": event.get("tags", [])
        }
        
        unwrapped = handler.unwrap(gift_wrap_data)
        
        if not unwrapped:
            print(f"{BOLD}[GiftWrap]{RESET} Failed to unwrap")
            return
        
        print(f"\n{BOLD}[GiftWrap]{RESET} From: {unwrapped.sender_pubkey[:16]}...")
        print(f"     Content: {unwrapped.content[:100]}...")
        
        # Store the sender's pubkey and rumor id for reply
        self._pending_reply_to = unwrapped.sender_pubkey
        self._pending_rumor_id = unwrapped.rumor_id
        
        # Process the message like a DM
        await self._process_message(unwrapped.sender_pubkey, unwrapped.content)
    
    def _get_private_key(self) -> Optional[str]:
        """Get our private key based on signing mode."""
        if self.nip46_signer:
            return self.nip46_signer._keys.secret_key().to_hex()
        elif self.nostr_client and self.nostr_client.keys:
            return self.nostr_client.keys.secret_key().to_hex()
        return None
    
    async def _process_message(self, sender: str, content: str):
        """Process incoming message and generate response."""
        if not self.llm_client:
            response = "Dumclaw is not configured with an LLM."
            await self.send_dm(sender, response)
            return
        
        # Add to conversation history
        self.conversation_history.append({
            "role": "user",
            "content": content
        })
        
        # Build system prompt
        system_prompt = f"""You are Dumclaw, a helpful AI assistant. 
You are running locally on the user's device.
Be concise and helpful in your responses."""
        
        try:
            print(f"{BOLD}[LLM]{RESET} Processing...")
            
            # Generate response
            result = self.llm_client.chat(
                model=self.config.get("llm.model", "qwen2:1.5b"),
                messages=[
                    {"role": "system", "content": system_prompt},
                    *self.conversation_history[-10:]  # Last 10 messages
                ]
            )
            
            response = result.get("message", {}).get("content", "")
            
            if response:
                print(f"{BOLD}[LLM]{RESET} Response: {response[:80]}...")
                self.conversation_history.append({
                    "role": "assistant",
                    "content": response
                })
                
                # Store in memory
                if self.memory:
                    user_id = self.memory.add_user(content)
                    assistant_id = self.memory.add_assistant(response)
                    
                    # Create embeddings if available
                    if self.embedder and self.embedder.is_available():
                        try:
                            user_emb = self.embedder.embed(content)
                            assistant_emb = self.embedder.embed(response)
                            self.memory.add_embedding(user_id, user_emb)
                            self.memory.add_embedding(assistant_id, assistant_emb)
                        except Exception as e:
                            print(f"{BOLD}[Memory]{RESET} Embedding error: {e}")
                
                # Reply as gift wrap
                await self.send_dm(sender, response, self._pending_rumor_id)
            else:
                await self.send_dm(sender, "Sorry, I couldn't generate a response.")
                
        except Exception as e:
            print(f"{BOLD}[LLM]{RESET} Error: {e}")
            await self.send_dm(sender, f"Error: {str(e)[:100]}")
            
    def _handle_shutdown(self, signum, frame):
        """Handle shutdown signals."""
        print("\nShutting down...")
        self.stop()
    
    def start(self, verbose: bool = False):
        """Start the agent."""
        if self.running:
            print("Agent is already running!")
            return
        
        if verbose:
            print(f"Starting Dumclaw agent: {self.config.get('agent.name')}")
            print(f"Mode: {self.config.get('network.mode')}")
            print(f"Signing: {self.config.get('signing.mode')}")
            print(f"Model: {self.config.get('llm.model')}")
            print(f"Tier: {self.config.get('llm.tier')}")
        
        self.running = True
        
        # Start network listener in background
        if self.config.get("network.mode") in ["nostr", "nostr_web"]:
            self._start_listener()
        
        # Start web server if enabled
        if self.config.get("web.enabled") and self.config.get("network.mode") in ["web", "nostr_web"]:
            self._start_web()
        
        # Main loop
        print(f"\n{self.config.get('agent.name')} is online!")
        print("Press Ctrl+C to stop.\n")
        
        while self.running:
            time.sleep(1)
    
    def _start_listener(self):
        """Start the Nostr listener in a separate thread."""
        def run_listener():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self.listen_for_messages())
            except Exception as e:
                print(f"{BOLD}[Listener]{RESET} Error: {e}")
        
        thread = threading.Thread(target=run_listener, daemon=True)
        thread.start()
        self.threads.append(thread)
    
    def _start_web(self):
        """Start the web server."""
        host = self.config.get("web.host")
        port = self.config.get("web.port")
        print(f"Web UI available at: http://{host}:{port}")
    
    def stop(self):
        """Stop the agent."""
        self.running = False
        if self.listener_task:
            self.listener_task.cancel()
        for thread in self.threads:
            thread.join(timeout=5)
        print("Agent stopped.")
    
    def status(self) -> dict:
        """Get agent status."""
        signing_mode = self.config.get("signing.mode", "bot_keys")
        
        npub = ""
        if signing_mode == "nip46" and self.nip46_signer:
            npub = self.nip46_signer.user_pubkey
        elif self.nostr_client and self.nostr_client.keys:
            npub = self.nostr_client.get_npub()
        
        return {
            "name": self.config.get("agent.name"),
            "npub": npub,
            "mode": self.config.get("network.mode"),
            "signing": signing_mode,
            "model": self.config.get("llm.model"),
            "tier": self.config.get("llm.tier"),
            "running": self.running,
        }


def start_agent(daemon: bool = False, verbose: bool = False):
    """Start the agent."""
    config = Config.load()
    
    if not config.is_initialized():
        print("Dumclaw not initialized. Run 'dumclaw init' first.")
        sys.exit(1)
    
    agent = DumclawAgent(config)
    
    if daemon:
        # Run in background
        thread = threading.Thread(target=agent.start, args=(verbose,), daemon=True)
        thread.start()
        print(f"Agent started in background (PID: {threading.get_ident()})")
    else:
        agent.start(verbose=verbose)


def stop_agent():
    """Stop the agent."""
    # TODO: Implement PID file based stopping
    print("Stopping agent...")


def show_status():
    """Show agent status."""
    config = Config.load()
    
    if not config.is_initialized():
        print("Dumclaw not initialized. Run 'dumclaw init' first.")
        sys.exit(1)
    
    agent = DumclawAgent(config)
    status = agent.status()
    
    npub = status['npub'] or "Not set"
    npub_display = npub[:20] + "..." if npub and len(npub) > 20 else npub
    
    print(f"""
{BOLD}Dumclaw Agent Status{RESET}
{'=' * 40}
Name:     {status['name']}
Npub:     {npub_display}
Signing:  {status['signing']}
Mode:     {status['mode']}
Model:    {status['model']}
Tier:     {status['tier']}
Running:  {status['running']}
""")


if __name__ == "__main__":
    start_agent(verbose=True)
