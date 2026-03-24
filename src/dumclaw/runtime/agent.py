"""
Dumclaw v2 - Agent Runtime (Gerald)
Main agent loop with Nostr integration
"""

import asyncio
import time
import threading
import signal
import sys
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
        
        # Register signal handlers
        signal.signal(signal.SIGINT, self._handle_shutdown)
        signal.signal(signal.SIGTERM, self._handle_shutdown)
        
        # Initialize Nostr client
        self._init_nostr()
    
    def _init_nostr(self):
        """Initialize Nostr client based on signing mode."""
        try:
            from dumclaw.network.nostr_client import NostrClient, SigningMode
            
            signing_mode = self.config.get("signing.mode", "bot_keys")
            mode = SigningMode.BOT_KEYS if signing_mode == "bot_keys" else SigningMode.NIP46
            
            self.nostr_client = NostrClient(signing_mode=mode)
            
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
    
    async def send_dm(self, recipient: str, content: str) -> bool:
        """Send a DM via Nostr."""
        if not self.nostr_client:
            print(f"{BOLD}[Agent]{RESET} Nostr client not initialized")
            return False
        
        try:
            relay = self.config.get("network.relay")
            event = await self.nostr_client.create_dm(recipient, content)
            success = await self.nostr_client.publish(event, relay)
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
        
        # Start network listener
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
        """Start the Nostr listener."""
        if self.config.get("network.strfry.enabled"):
            relay = self.config.get("network.strfry.url")
        else:
            relay = self.config.get("network.relay")
        
        print(f"Connecting to relay: {relay}")
    
    def _start_web(self):
        """Start the web server."""
        host = self.config.get("web.host")
        port = self.config.get("web.port")
        print(f"Web UI available at: http://{host}:{port}")
    
    def stop(self):
        """Stop the agent."""
        self.running = False
        for thread in self.threads:
            thread.join(timeout=5)
        print("Agent stopped.")
    
    def status(self) -> dict:
        """Get agent status."""
        signing_mode = self.config.get("signing.mode", "bot_keys")
        
        return {
            "name": self.config.get("agent.name"),
            "npub": self.config.get("agent.npub", ""),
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
