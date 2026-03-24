"""
Dumclaw v2 - Agent Runtime (Gerald)
Main agent loop
"""

import time
import threading
import signal
import sys
from pathlib import Path
from typing import Optional

from dumclaw.config import Config

class DumclawAgent:
    """Main Dumclaw agent runtime."""
    
    def __init__(self, config: Optional[Config] = None):
        self.config = config or Config.load()
        self.running = False
        self.threads = []
        
        # Register signal handlers
        signal.signal(signal.SIGINT, self._handle_shutdown)
        signal.signal(signal.SIGTERM, self._handle_shutdown)
    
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
        # TODO: Implement actual listener
    
    def _start_web(self):
        """Start the web server."""
        host = self.config.get("web.host")
        port = self.config.get("web.port")
        print(f"Web UI available at: http://{host}:{port}")
        # TODO: Implement actual web server
    
    def stop(self):
        """Stop the agent."""
        self.running = False
        for thread in self.threads:
            thread.join(timeout=5)
        print("Agent stopped.")
    
    def status(self) -> dict:
        """Get agent status."""
        return {
            "name": self.config.get("agent.name"),
            "npub": self.config.get("agent.npub"),
            "mode": self.config.get("network.mode"),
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
    
    print(f"""
{BOLD}Dumclaw Agent Status{RESET}
{'=' * 40}
Name:     {status['name']}
Npub:     {status['npub'][:20]}...
Mode:     {status['mode']}
Model:    {status['model']}
Tier:     {status['tier']}
Running:  {status['running']}
""")


if __name__ == "__main__":
    start_agent(verbose=True)
