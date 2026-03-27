"""
Dumclaw v2 - Onboarding Wizard
Interactive CLI setup for new users
"""

import sys
import os
from pathlib import Path
from typing import Optional

try:
    from simple_term_menu import TerminalMenu
    HAS_MODERN_MENU = True
except ImportError:
    HAS_MODERN_MENU = False

# ANSI colors
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"
CLEAR = "\033[2J"

def clear_screen():
    print(CLEAR, end="")

def get_input(prompt: str) -> str:
    """Get user input using standard Python input()."""
    try:
        print(prompt, end="", flush=True)
        result = sys.stdin.readline()
        if not result:
            return ""
        return result.strip()
    except (EOFError, KeyboardInterrupt):
        return ""

def input_with_default(prompt: str, default: str) -> str:
    """Get input with a default value."""
    value = get_input(f"{prompt} [{default}]: ").strip()
    return value if value else default

def confirm(prompt: str, default: bool = False) -> bool:
    """Ask for confirmation with modern menu when possible."""
    if HAS_MODERN_MENU:
        try:
            options = ["Yes", "No"] if default else ["No", "Yes"]
            menu = TerminalMenu(
                options,
                title=prompt,
                menu_cursor="→ ",
                menu_cursor_style=("fg_green", "bold"),
                menu_highlight_style=("fg_yellow", "bold"),
                cycle_cursor=True,
                clear_screen=False,
            )
            idx = menu.show()
            if idx is None:
                return default
            return idx == 0 if default else idx == 1
        except Exception:
            pass

    suffix = " [Y/n]" if default else " [y/N]"
    while True:
        response = get_input(f"{prompt}{suffix}: ").strip().lower()
        if not response:
            return default
        if response in ['y', 'yes']:
            return True
        if response in ['n', 'no']:
            return False
        print(f"{YELLOW}Please answer y or n{RESET}")

def select_option(prompt: str, options: list, default: int = 0) -> int:
    """Modern arrow-key menu on Linux."""
    if HAS_MODERN_MENU:
        try:
            menu = TerminalMenu(
                options,
                title=prompt,
                menu_cursor="→ ",
                menu_cursor_style=("fg_green", "bold"),
                menu_highlight_style=("fg_yellow", "bold"),
                cycle_cursor=True,
                clear_screen=False,
                initial_index=default,
            )
            idx = menu.show()
            if idx is not None:
                return idx
            return default
        except Exception:
            pass

    print(f"\n{prompt}")
    for i, option in enumerate(options):
        marker = ">" if i == default else " "
        print(f"  {marker} [{i+1}] {option}")
    
    while True:
        try:
            response = get_input("\nSelect option (number): ").strip()
            if not response:
                return default
            idx = int(response) - 1
            if 0 <= idx < len(options):
                return idx
        except ValueError:
            pass
        print(f"{YELLOW}Invalid selection. Enter a number.{RESET}")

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

def run_wizard(name: Optional[str] = None, force: bool = False, defaults: bool = False):
    """Run the onboarding wizard.
    
    Args:
        name: Optional name for the assistant
        force: Force reinitialize even if already initialized
        defaults: Use all default values (skip interactive prompts)
    """
    clear_screen()
    print_banner()
    
    print(f"{GREEN}Welcome to Dumclaw v2!{RESET}")
    print("Let's set up your personal AI assistant.\n")
    
    # Check if already initialized
    from dumclaw.config import Config
    config = Config.load()
    
    if config.is_initialized() and not force:
        print(f"{YELLOW}Dumclaw is already initialized.{RESET}")
        print("Use --force to reinitialize.")
        return
    
    # Step 1: Name your assistant
    if defaults:
        agent_name = name or "Dumclaw"
        print_step(1, 3, "Name your assistant")
        print(f"Using default name: {agent_name}\n")
    else:
        print_step(1, 3, "Name your assistant")
        print("Give your AI assistant a name. This is YOUR persona.\n")
        agent_name = input_with_default("What should we call your assistant", "Dumclaw")
    
    # Step 2: Persona
    if defaults:
        persona = "professional"
        print_step(2, 3, "Persona")
        print("Using default persona: Professional\n")
    else:
        print_step(2, 3, "Persona")
        print("Choose how your assistant responds.\n")
        
        personas = [
            "Professional - Helpful, clear, efficient",
            "Friendly - Warm, conversational, approachable", 
            "Grumpy (Gerald style) - Blunt, no-nonsense, witty"
        ]
        persona_idx = select_option("Choose a persona:", personas, default=0)
        
        persona_map = {
            0: "professional",
            1: "friendly",
            2: "grumpy"
        }
        persona = persona_map[persona_idx]
    
    # Step 3: Nostr
    print_step(3, 3, "Nostr Setup")
    print("Nostr is optional but recommended for decentralized identity.\n")
    
    nostr_choice = select_option(
        "How would you like to set up Nostr?",
        ["Connect bunker (RECOMMENDED)", "Paste nsec", "Skip (Web UI only)"],
        default=0
    )
    
    npub = None
    nsec = None
    bunker_uri = None
    mode = "web_only"
    
    if nostr_choice == 0:
        # Connect bunker
        print("\nConnecting to bunker (NIP-46 remote signer)...\n")
        
        # Relay configuration
        print("Relays are used to discover and communicate with your bunker.")
        relays = ["wss://nip17.com", "wss://relay.primal.net"]
        relay_choice = confirm("Use default relays?", default=True)
        
        if not relay_choice:
            relay_input = input_with_default(
                "Enter relays (comma separated)",
                ",".join(relays)
            )
            relays = [r.strip() for r in relay_input.split(",")]
        
        print(f"\nUsing relays: {', '.join(relays)}\n")
        
        bunker_method = select_option(
            "How would you like to connect?",
            ["Paste bunker URI", "Show QR code"]
        )
        
        if bunker_method == 0:
            # User pastes their bunker URI
            print("\nPaste your bunker URI (from Bunker app):")
            bunker_uri = get_input("URI: ").strip()
            mode = "nostr_web"
            print(f"\n{GREEN}Bunker configured!{RESET}")
        else:
            # Show QR code
            try:
                import qrcode
                from dumclaw.setup.flow import SetupFlow, generate_uri_display
                setup = SetupFlow()
                qr_data = setup.generate_qr_data(relays=relays)
                uri = qr_data["uri"]
                
                qr = qrcode.QRCode(
                    version=None,
                    error_correction=qrcode.constants.ERROR_CORRECT_L,
                    box_size=2,
                    border=1,
                )
                qr.add_data(uri)
                qr.make(fit=True)
                
                print(f"{GREEN}Scan this QR with Bunker app:{RESET}\n")
                qr.print_ascii()
                print()
                print(generate_uri_display(uri))
                print(f"Relays: {', '.join(relays)}\n")
                
                bunker_uri = uri
                mode = "nostr_web"
                get_input(f"{GREEN}Press Enter when Bunker is connected...{RESET}")
                print(f"{GREEN}Bunker connected!{RESET}")
            except Exception as e:
                print(f"{YELLOW}QR failed: {e}{RESET}")
                print("You can set up bunker later via: dumclaw bunker connect")
                bunker_uri = None
        
    elif nostr_choice == 1:
        # Paste nsec
        print("\nPaste your nsec (starts with nsec1):")
        nsec = get_input("nsec: ").strip()
        try:
            from dumclaw.network.keys import NostrKeypair
            keypair = NostrKeypair.from_nsec(nsec)
            npub = keypair.npub
            print(f"\n{GREEN}Valid keypair loaded!{RESET}")
            mode = "nostr_web"
        except Exception as e:
            print(f"{RED}Invalid nsec: {e}{RESET}")
            return
    else:
        # Skip - generate keys for addressing
        print("\nSkipping Nostr setup.")
        print("You can add Nostr identity later via browser or CLI.\n")
        
        # Generate keys for addressing (not signing)
        try:
            from dumclaw.network.keys import NostrKeypair
            keypair = NostrKeypair.generate()
            npub = keypair.npub
            nsec = keypair.nsec  # Keep for recovery
            print(f"{GREEN}Generated addressing keys (for recovery):{RESET}")
            print(f"  npub: {npub[:20]}...")
            print(f"\n{YELLOW}Save this nsec for recovery:{RESET}")
            print(f"  {nsec}")
            if not confirm("Continue without saving?", default=False):
                print("\nSave your nsec somewhere safe!")
        except Exception as e:
            print(f"Could not generate keys: {e}")
    
    # Save configuration
    print("\n" + "=" * 50)
    print(f"{GREEN}Saving configuration...{RESET}")
    
    # Use config.set() for safe nested key setting
    config.set("agent.name", agent_name)
    if npub:
        config.set("agent.npub", npub)
    config.set("agent.persona", persona)
    
    config.set("network.mode", mode)
    
    if bunker_uri:
        config.set("signing.mode", "nip46")
        config.set("signing.nip46_uri", bunker_uri)
    
    config.set("llm.model", "granite4:1b")
    config.set("llm.tier", "dumclaw")
    
    config.set("privacy.shield_enabled", True)
    config.set("privacy.cloud_escalation", False)
    
    # Create directories
    config.ensure_directories()
    
    # Save
    config.save()
    
    print(f"\n{GREEN}✓ Configuration saved!{RESET}")
    print(f"\n{BOLD}Your Dumclaw assistant '{agent_name}' is ready!{RESET}")
    
    print(f"""
Summary:
  Name: {agent_name}
  Persona: {persona}
  Mode: {mode}
  Npub: {npub[:20] + '...' if npub else 'Not set'}

Next steps:
  dumclaw web     - Start web interface
  dumclaw status - Check status
  dumclaw bunker - Connect bunker later
  
Complete setup in browser at http://localhost:8080
""")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Dumclaw Setup Wizard")
    parser.add_argument("--name", help="Assistant name")
    parser.add_argument("--force", action="store_true", help="Force reinitialize")
    args = parser.parse_args()
    
    run_wizard(name=args.name, force=args.force)
