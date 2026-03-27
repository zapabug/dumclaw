"""
Dumclaw v2 - Onboarding Wizard
Interactive CLI setup for new users
"""

import sys
import os
from pathlib import Path
from typing import Optional

# ANSI colors
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"
CLEAR = "\033[2J"

def clear_screen():
    print(CLEAR, end="")

def print_banner():
    print(f"""
{GREEN}
    ██████╗  ██████╗  ██████╗ ███╗   ███╗    ██╗███╗   ██╗
    ██╔══██╗██╔════╝ ██╔═══██╗████╗ ████║   ███████║████╗ ███║
    ██████╔╝██║  ███╗██║   ██║██╔████╔██║   ╚════██║██╔████╔██║
    ██╔═══╝ ██║   ██║██║   ██║██║╚██╔╝██║      ██╔╝██║╚██╔╝██║
    ██║     ╚██████╔╝╚██████╔╝██║ ╚═╝ ██║      ██║ ██║ ╚═╝ ██║
    ╚═╝      ╚═════╝  ╚═════╝ ╚═╝     ╚═╝      ╚═╝ ╚═╝     ╚═╝
{RESET}
{BOLD}                    v2.0 - Local AI Platform{RESET}
""")

def print_step(step: int, total: int, title: str):
    print(f"\n{BOLD}[{step}/{total}] {title}{RESET}\n")

def input_with_default(prompt: str, default: str) -> str:
    """Get input with a default value."""
    value = input(f"{prompt} [{default}]: ").strip()
    return value if value else default

def confirm(prompt: str, default: bool = False) -> bool:
    """Ask for confirmation."""
    suffix = " [Y/n]" if default else " [y/N]"
    while True:
        response = input(f"{prompt}{suffix}: ").strip().lower()
        if not response:
            return default
        if response in ['y', 'yes']:
            return True
        if response in ['n', 'no']:
            return False
        print(f"{YELLOW}Please answer y or n{RESET}")

def select_option(prompt: str, options: list, default: int = 0) -> int:
    """Let user select from options."""
    print(f"\n{prompt}")
    for i, option in enumerate(options):
        marker = ">" if i == default else " "
        print(f"  {marker} [{i+1}] {option}")
    
    while True:
        try:
            response = input("\nSelect option: ").strip()
            if not response:
                return default
            idx = int(response) - 1
            if 0 <= idx < len(options):
                return idx
        except ValueError:
            pass
        print(f"{YELLOW}Invalid selection{RESET}")

def run_wizard(name: Optional[str] = None, force: bool = False):
    """Run the onboarding wizard."""
    clear_screen()
    print_banner()
    
    print(f"{GREEN}Welcome to Dumclaw v2!{RESET}")
    print("Let's set up your local AI agent.\n")
    
    # Check if already initialized
    from dumclaw.config import Config
    config = Config.load()
    
    if config.is_initialized() and not force:
        print(f"{YELLOW}Dumclaw is already initialized.{RESET}")
        print(f"Use --force to reinitialize.")
        return
    
    # Step 1: Name your agent
    print_step(1, 7, "Name your agent")
    agent_name = name or input_with_default("What should we call your agent", "Gerald")
    
    # Step 2: Generate or import Nostr keys
    print_step(2, 7, "Nostr Identity")
    
    from dumclaw.network.keys import NostrKeypair
    
    print("\nDumclaw uses Nostr for decentralized communication.")
    print("Your agent needs a cryptographic keypair to receive messages.\n")
    
    key_option = select_option(
        "How would you like to set up your keys?",
        ["Generate new keypair (recommended)", "Import existing nsec"]
    )
    
    if key_option == 0:
        print("\nGenerating new keypair...")
        keypair = NostrKeypair.generate()
        print(f"\n{GREEN}Your agent's public key:{RESET}")
        print(f"  {keypair.npub}")
        print(f"\n{YELLOW}IMPORTANT: Save your private key!{RESET}")
        print(f"  {keypair.nsec}")
        
        if not confirm("Continue without saving private key", default=False):
            print("\nPrivate key not saved. You can add it later in config.")
        
        npub = keypair.npub
        nsec = keypair.nsec
    else:
        print("\nPaste your nsec (starts with nsec1):")
        nsec = input("nsec: ").strip()
        try:
            keypair = NostrKeypair.from_nsec(nsec)
            npub = keypair.npub
            print(f"\n{GREEN}Valid keypair loaded!{RESET}")
        except Exception as e:
            print(f"{RED}Invalid nsec: {e}{RESET}")
            return
    
    # Step 3: Communication mode
    print_step(3, 7, "Communication Mode")
    
    modes = [
        "Nostr + Web UI (recommended)",
        "Nostr only",
        "Web UI only (local, no network)"
    ]
    mode_idx = select_option("How should users communicate with your agent?", modes)
    
    mode_map = {
        0: "nostr_web",
        1: "nostr_only", 
        2: "web_only"
    }
    mode = mode_map[mode_idx]
    
    # Step 4: Relay configuration
    print_step(4, 7, "Relay Configuration")
    
    print("\nRelays are servers that distribute Nostr messages.")
    
    use_strfry = confirm("Use local strfry relay for advanced filtering?", default=False)
    
    strfry_url = None
    sync_relays = ["wss://relay.snort.social"]
    
    if use_strfry:
        print("\nstrfry provides relay-level filtering for better security.")
        strfry_url = input_with_default(
            "strfry WebSocket URL",
            "ws://127.0.0.1:7777"
        )
        
        print("\nSync from public relays:")
        relay_input = input_with_default(
            "Relays to sync from (comma separated)",
            "wss://relay.snort.social, wss://relay.damus.io"
        )
        sync_relays = [r.strip() for r in relay_input.split(",")]
    
    # Step 5: Persona
    print_step(5, 7, "Agent Persona")
    
    personas = ["Grumpy (Gerald style)", "Friendly", "Custom"]
    persona_idx = select_option("What personality should your agent have?", personas)
    
    persona_map = {
        0: "grumpy",
        1: "friendly",
        2: "custom"
    }
    persona = persona_map[persona_idx]
    
    # Step 6: Model configuration
    print_step(6, 7, "Model Configuration")
    
    from dumclaw.runtime.tier import ModelDetector
    
    print("\nDetecting available models...")
    detector = ModelDetector()
    result = detector.detect()
    
    print(detector.format_detection_result(result))
    
    if result.inference_model:
        use_detected = confirm(f"Use {result.inference_model.name}?", default=True)
        if use_detected:
            model = result.inference_model.name
            tier = result.inference_model.tier
        else:
            model = input_with_default("Model name", "granite4:1b")
            tier = "dumclaw"  # Default
    else:
        print(f"\n{YELLOW}No models detected.{RESET}")
        print("Install Ollama and pull a model, or use default.")
        model = input_with_default("Model name", "granite4:1b")
        tier = "dumclaw"
    
    # Step 7: Privacy settings
    print_step(7, 7, "Privacy Settings")
    
    print("\nDumclaw protects your privacy by default.")
    print("- Only your agent's public key is shared")
    print("- Your identity is never exposed to the network\n")
    
    privacy_shield = True  # Always enabled by default
    cloud_escalation = confirm("Enable cloud model escalation (Dumbclaw Pro)?", default=False)
    
    # Save configuration
    print("\n" + "=" * 50)
    print(f"{GREEN}Saving configuration...{RESET}")
    
    config.data["agent"]["name"] = agent_name
    config.data["agent"]["npub"] = npub
    config.data["agent"]["nsec"] = nsec
    config.data["agent"]["persona"] = persona
    
    config.data["network"]["mode"] = mode
    config.data["network"]["strfry"]["enabled"] = use_strfry
    if strfry_url:
        config.data["network"]["strfry"]["url"] = strfry_url
    config.data["network"]["strfry"]["sync_from"] = sync_relays
    
    config.data["llm"]["model"] = model
    config.data["llm"]["tier"] = tier
    
    config.data["privacy"]["shield_enabled"] = privacy_shield
    config.data["privacy"]["cloud_escalation"] = cloud_escalation
    
    # Create directories
    config.ensure_directories()
    
    # Save
    config.save()
    
    print(f"\n{GREEN}✓ Configuration saved!{RESET}")
    print(f"\n{BOLD}Your Dumclaw agent is ready!{RESET}")
    print(f"""
Summary:
  Name: {agent_name}
  Public key: {npub[:20]}...
  Mode: {mode}
  Model: {model}
  Tier: {tier}
  
Commands:
  dumclaw start    - Start your agent
  dumclaw web     - Open web interface
  dumclaw status   - Check agent status
""")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Dumclaw Setup Wizard")
    parser.add_argument("--name", help="Agent name")
    parser.add_argument("--force", action="store_true", help="Force reinitialize")
    args = parser.parse_args()
    
    run_wizard(name=args.name, force=args.force)
