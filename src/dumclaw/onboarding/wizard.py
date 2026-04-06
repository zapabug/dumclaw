"""
Dumclaw v2 - Onboarding Wizard
Modern interactive CLI setup
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    from InquirerPy import inquirer

    HAS_INQUIRER = False  # Disabled - conflicts with async event loops
except ImportError:
    HAS_INQUIRER = False

GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"
CLEAR = "\033[2J"

DEFAULT_RELAYS = ["wss://relay.nip46.com", "wss://relay.primal.net", "wss://relay.snort.social"]


def clear_screen() -> None:
    print(CLEAR, end="")


def get_input(prompt: str) -> str:
    try:
        print(prompt, end="", flush=True)
        result = sys.stdin.readline()
        return result.strip() if result else ""
    except (EOFError, KeyboardInterrupt):
        return ""


def input_with_default(prompt: str, default: str) -> str:
    value = get_input(f"{prompt} [{default}]: ")
    return value if value else default


def confirm(prompt: str, default: bool = False) -> bool:
    if HAS_INQUIRER:
        return inquirer.confirm(message=prompt, default=default, qmark="").execute()

    suffix = " [Y/n]" if default else " [y/N]"
    while True:
        response = get_input(f"{prompt}{suffix}: ").strip().lower()
        if not response:
            return default
        if response in ["y", "yes"]:
            return True
        if response in ["n", "no"]:
            return False
        print(f"{YELLOW}Please answer y or n{RESET}")


def select_option(prompt: str, options: list[str], default: int = 0) -> int:
    if HAS_INQUIRER:
        selected = inquirer.select(
            message=prompt,
            choices=options,
            default=options[default],
            pointer="❯ ",
            qmark="",
            border=True,
            cycle=True,
        ).execute()
        return options.index(selected)

    print(f"\n{prompt}")
    for i, option in enumerate(options):
        marker = ">" if i == default else " "
        print(f"  {marker} [{i + 1}] {option}")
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


def print_banner() -> None:
    print(f"""
{GREEN}
██████╗ ██╗   ██╗███╗   ███╗ ██████╗██╗      █████╗ ██╗    ██╗
██╔══██╗██║   ██║████╗ ████║██╔════╝██║     ██╔══██╗██║    ██║
██║  ██║██║   ██║██╔████╔██║██║     ██║     ███████║██║ █╗ ██║
██║  ██║██║   ██║██║╚██╔╝██║██║     ██║     ██╔══██║██║███╗██║
██████╔╝╚██████╔╝██║ ╚═╝ ██║╚██████╗███████╗██║  ██║╚███╔███╔╝
╚═════╝  ╚═════╝ ╚═╝     ╚═╝ ╚═════╝╚══════╝╚═╝  ╚═╝ ╚══╝╚══╝
{RESET}
{BOLD}                    v2.0 - Local AI Platform{RESET}
""")


def print_privacy_message() -> None:
    """Print privacy-first message on first run."""
    print(f"""
{BOLD}Privacy First:{RESET}
  Your keys. Your data. Your AI.

  • All data stays on your device
  • Keys are generated locally
  • No cloud dependencies (unless you choose)
  • Memories encrypted with your keys
""")


def print_step(step: int, total: int, title: str) -> None:
    print(f"\n{BOLD}[{step}/{total}] {title}{RESET}\n")


def generate_uri_display(uri: str) -> str:
    """Display full URI without truncation."""
    lines = ["", "  URI:", "  " + "-" * 60, "  " + uri, "  " + "-" * 60]
    return "\n".join(lines)


def check_ollama_health() -> tuple[bool, str]:
    """Check if Ollama is running and accessible."""
    from dumclaw.llm.ollama import OllamaClient

    client = OllamaClient()
    return client.health_check()


def select_ollama_model() -> str | None:
    """Prompt user to select an Ollama model."""
    from dumclaw.llm.ollama import OllamaClient

    print(f"\n{GREEN}Checking Ollama...{RESET}")

    is_healthy, message = check_ollama_health()

    if not is_healthy:
        print(f"{YELLOW}{message}{RESET}")
        print("\nYou can set up Ollama later or use default model.")
        if confirm("Continue anyway?", default=True):
            return "granite4:1b"
        return None

    print(f"{GREEN}✓ {message}{RESET}")

    client = OllamaClient()
    models = client.list_local_models()

    if not models:
        print(f"{YELLOW}No local models found.{RESET}")
        print("Pull a model with: ollama pull granite4:1b")
        if confirm("Continue with default model?", default=True):
            return "granite4:1b"
        return None

    print(f"\nFound {len(models)} local model(s):")
    model_names: list[str] = [m["name"] for m in models]

    for i, model in enumerate(models, 1):
        size_mb = model.get("size", 0) / (1024 * 1024)
        print(f"  {i}. {model['name']} ({size_mb:.1f} MB)")

    default_model = "granite4:1b" if "granite4:1b" in model_names else model_names[0]
    default_idx = model_names.index(default_model) if default_model in model_names else 0

    if len(models) == 1:
        print(f"\n{GREEN}Using: {default_model}{RESET}")
        return default_model

    model_idx = select_option(
        "Select model to use:",
        model_names,
        default=default_idx,
    )

    selected = model_names[model_idx]
    print(f"{GREEN}Selected: {selected}{RESET}")
    return selected


async def _run_wizard_async(
    name: str | None = None, force: bool = False, defaults: bool = False
) -> None:
    clear_screen()
    print_banner()

    print(f"{GREEN}Welcome to Dumclaw v2!{RESET}")
    print("Let's set up your personal AI assistant.\n")

    print_privacy_message()

    from dumclaw.config import Config
    from dumclaw.network.keys import NostrKeypair

    config = Config.load()

    if config.is_initialized() and not force:
        print(f"{YELLOW}Dumclaw is already initialized.{RESET}")
        print("Use --force to reinitialize.")
        return

    # Step 1: Name
    agent_name = name or "Dumclaw"
    if not defaults:
        print_step(1, 3, "Name your assistant")
        print("Give your AI assistant a name.\n")
        agent_name = input_with_default("What should we call your assistant", "Dumclaw")

    # Step 2: Persona
    persona = "professional"
    if not defaults:
        print_step(2, 3, "Persona")
        print("Choose how your assistant responds.\n")

        personas = [
            "Reluctant - Sarcastic, never apologizes, does the task anyway",
            "Professional - Proactive, confirms details, efficient",
            "Friendly - Warm, conversational, normal",
        ]
        persona_idx = select_option("Choose a persona:", personas, default=0)
        persona_map = {0: "reluctant", 1: "professional", 2: "friendly"}
        persona = persona_map[persona_idx]

    # Step 3: SETUP
    print_step(3, 3, "SETUP")

    setup_options = ["Bunker", "Generate new keypair", "Paste nsec", "Skip"]
    setup_choice = select_option("Choose setup option:", setup_options, default=0)

    npub = None
    nsec = None
    bunker_uri = None
    actual_bunker_pubkey = None
    nostr_mode = "web_only"
    runtime_mode = "cli"  # Default to CLI mode
    relays = DEFAULT_RELAYS.copy()

    if setup_choice == 0:
        # Bunker
        bunker_options = ["Paste URI", "Generate QR"]
        bunker_method = select_option("Bunker setup:", bunker_options, default=0)
        setup = None  # type: SetupFlow | None  # Initialize for both paths

        if bunker_method == 0:
            # Paste URI - use relays from URI (user's best relays)
            print("\nPaste your bunker URI (from Bunker app):")
            bunker_uri = get_input("URI: ").strip()

            from dumclaw.setup.flow import SetupFlow

            try:
                setup = SetupFlow()
                parsed = setup.setup_from_uri(bunker_uri)

                actual_bunker_pubkey = parsed["bunker_pubkey"]
                bunker_secret = parsed.get("secret")
                relays = parsed.get("relays", [])
                npub = None  # Dumclaw doesn't have its own key in bunker mode

                print(f"\n{GREEN}Bunker configured!{RESET}")
                print(f"Bunker pubkey: {actual_bunker_pubkey[:20]}...")
                print(f"Relays: {', '.join(relays)}")
            except Exception as e:
                print(f"{YELLOW}Could not parse bunker URI: {e}{RESET}")
                bunker_uri = None
                actual_bunker_pubkey = None
                bunker_secret = None

            nostr_mode = "nostr_web"
            runtime_mode = "nostr"
            setup = None  # No setup needed for paste flow

        else:
            # Generate QR
            try:
                import qrcode

                from dumclaw.config import Config
                from dumclaw.setup.flow import SetupFlow

                config = Config.load()

                setup = SetupFlow()
                # QR flow: use our default NIP-46 relays (ignore old relay list)
                qr_data = setup.generate_qr_data()
                uri = qr_data["uri"]
                temp_pubkey = qr_data["client_pubkey"]

                qr = qrcode.QRCode(
                    version=None,
                    error_correction=qrcode.constants.ERROR_CORRECT_L,
                    box_size=2,
                    border=1,
                )
                qr.add_data(uri)
                qr.make(fit=True)

                print(f"\n{GREEN}Scan this QR with your Bunker app:{RESET}\n", flush=True)
                qr.print_ascii()
                print(generate_uri_display(uri), flush=True)
                print(f"Default relays: {', '.join(relays)}\n", flush=True)

                bunker_uri = uri
                npub = temp_pubkey
                nostr_mode = "nostr_web"
                runtime_mode = "nostr"
                actual_bunker_pubkey = None

                bunker_secret = None  # Initialize for QR flow

                print(f"{YELLOW}Waiting for bunker connection...{RESET}", flush=True)
                print("(Approve the connection in your Bunker app)\n", flush=True)

                import asyncio

                assert setup is not None, "setup should be assigned before this point"
                assert setup.state is not None, "setup.state should be initialized"
                assert setup.keys is not None, "setup.keys should be initialized"
                original_secret = setup.state.secret
                original_client_nsec = setup.keys.secret_key().to_hex()
                original_client_npub = setup.keys.public_key().to_hex()

                async def attempt_connection(max_retries: int = 3) -> str | None:
                    for attempt in range(1, max_retries + 1):
                        if attempt > 1:
                            print(f"\n{YELLOW}Retry {attempt}/{max_retries}...{RESET}")
                            print("(Make sure Bunker app is open)\n")

                        try:
                            result = await setup.wait_for_connection(timeout=60)
                            if result:
                                return result
                            print(f"{YELLOW}Connection timed out.{RESET}")
                        except TimeoutError as e:
                            print(f"{YELLOW}{e}{RESET}")

                        if attempt < max_retries:
                            retry_options = ["Scan QR again", "Try paste flow", "Skip bunker setup"]
                            retry_choice = select_option(
                                "Connection failed. Choose an option:", retry_options, default=0
                            )
                            if retry_choice == 1:
                                return "paste_flow"
                            elif retry_choice == 2:
                                return None

                    return None

                try:
                    loop = asyncio.get_running_loop()
                except RuntimeError:
                    loop = None

                if loop:
                    actual_bunker_pubkey = await attempt_connection()
                else:
                    actual_bunker_pubkey = asyncio.run(attempt_connection())

                if actual_bunker_pubkey == "paste_flow":
                    print(f"\n{GREEN}Switching to paste flow...{RESET}")
                    print("\nPaste your bunker URI (bunker://... or nostrconnect://...):")
                    paste_uri = get_input("URI: ").strip()
                    if paste_uri:
                        from dumclaw.setup.flow import SetupFlow

                        try:
                            paste_setup = SetupFlow()
                            parsed = paste_setup.setup_from_uri(paste_uri)
                            actual_bunker_pubkey = parsed.get("bunker_pubkey")
                            bunker_secret = parsed.get("secret")
                            relays = parsed.get("relays", [])
                            config.set("signing.bunker_pubkey", actual_bunker_pubkey)
                            config.set("signing.client_nsec", original_client_nsec)
                            config.set("signing.client_secret", original_secret)
                            config.set("signing.relays", json.dumps(relays))
                            if bunker_secret:
                                config.set("signing.bunker_secret", bunker_secret)
                            config.save()
                            keys_file = Path.home() / ".dumclaw" / "client_keys.json"
                            keys_file.parent.mkdir(parents=True, exist_ok=True)
                            keys_file.write_text(
                                json.dumps(
                                    {
                                        "client_nsec": original_client_nsec,
                                        "client_npub": original_client_npub,
                                        "bunker_pubkey": actual_bunker_pubkey,
                                        "relays": relays,
                                    }
                                )
                            )
                            print(f"{GREEN}Bunker configured via paste flow!{RESET}")
                            actual_bunker_pubkey = None
                        except Exception as e:
                            print(f"{RED}Failed to parse bunker URI: {e}{RESET}")
                            actual_bunker_pubkey = None
                    else:
                        actual_bunker_pubkey = None

                if actual_bunker_pubkey and actual_bunker_pubkey != "paste_flow":
                    print(f"\n{GREEN}Bunker connected!{RESET}")
                    print("Connection established - you are responsible for this app")

                    config.set("signing.bunker_pubkey", actual_bunker_pubkey)
                    config.set("signing.client_nsec", original_client_nsec)
                    config.set("signing.client_secret", original_secret)
                    if isinstance(setup.state.relays, list):
                        config.set("signing.relays", json.dumps(setup.state.relays))
                    else:
                        config.set("signing.relays", setup.state.relays)
                    if setup.state.secret and setup.state.secret != original_secret:
                        config.set("signing.bunker_secret", setup.state.secret)
                        print("Bunker secret saved")
                    config.save()

                    keys_file = Path.home() / ".dumclaw" / "client_keys.json"
                    keys_file.parent.mkdir(parents=True, exist_ok=True)
                    keys_file.write_text(
                        json.dumps(
                            {
                                "client_nsec": original_client_nsec,
                                "client_npub": original_client_npub,
                                "client_secret": original_secret,
                            }
                        )
                    )
                    print("Keys saved to client_keys.json")
                    print("Configuration saved!")
                    print("Use 'set admin <npub>' to set your npub (will request Amber approval)")
                elif actual_bunker_pubkey is None:
                    print(f"\n{RED}Bunker connection failed.{RESET}")
                    print("You can set up bunker later via: dumclaw bunker connect")
                    bunker_uri = None
                    nostr_mode = "web_only"
                    runtime_mode = "cli"
            except Exception as e:
                print(f"{RED}QR setup failed: {e}{RESET}")
                print("You can set up bunker later via: dumclaw bunker connect")
                bunker_uri = None
                nostr_mode = "web_only"
                runtime_mode = "cli"

    elif setup_choice == 1:
        # Generate new keypair
        print("\nGenerating new Nostr keypair...")
        keypair = NostrKeypair.generate()
        npub = keypair.npub
        nsec = keypair.nsec
        nostr_mode = "nostr_web"
        runtime_mode = "nostr"

        print(f"\n{GREEN}Keypair generated!{RESET}")
        print(f"  npub: {npub}")
        print(f"\n{YELLOW}IMPORTANT - Save your private key (nsec):{RESET}")
        print(f"  {nsec}")
        print()

        if not confirm("Have you saved your private key?", default=False):
            print("\nPlease save it now, then continue.")
            get_input("Press Enter when ready...")

    elif setup_choice == 2:
        # Paste nsec
        print("\nPaste your nsec (starts with nsec1):")
        nsec = get_input("nsec: ").strip()

        try:
            keypair = NostrKeypair.from_nsec(nsec)
            npub = keypair.npub
            nostr_mode = "nostr_web"
            runtime_mode = "nostr"
            print(f"\n{GREEN}Valid keypair loaded!{RESET}")
            print(f"npub: {npub}")
        except Exception as e:
            print(f"{RED}Invalid nsec: {e}{RESET}")
            return

    else:
        # Skip - generate keypair for future use
        print("\nSkipping advanced setup.")
        print("Generating a keypair for future use...\n")

        keypair = NostrKeypair.generate()
        npub = keypair.npub
        nsec = keypair.nsec
        nostr_mode = "web_only"
        runtime_mode = "cli"  # CLI mode - Nostr features disabled

        print(f"Generated npub: {npub}")
        print(f"\n{YELLOW}Save this nsec for recovery:{RESET}")
        print(f"  {nsec}")

        if not confirm("Save your nsec now?", default=False):
            print("\nSave it before continuing!")

    # Save configuration
    print("\n" + "=" * 50)
    print(f"{GREEN}Saving configuration...{RESET}")

    config.set("agent.name", agent_name)
    config.set("agent.persona", persona)

    if npub:
        config.set("agent.npub", npub)
    if nsec:
        config.set("agent.nsec", nsec)

    config.set("runtime.mode", runtime_mode)
    config.set("network.mode", nostr_mode)
    config.set("network.relays", relays)

    if bunker_uri:
        config.set("signing.mode", "nip46")
        config.set("signing.nip46_uri", bunker_uri)
        config.set("signing.bunker_pubkey", None)
        config.set("signing.bunker_secret", None)
        config.set("signing.nip46_relays", None)
        config.set("signing.relays", None)
        config.set("signing.client_nsec", None)
        if actual_bunker_pubkey:
            config.set("signing.bunker_pubkey", actual_bunker_pubkey)
            print(f"  Bunker pubkey: {actual_bunker_pubkey[:16]}...")
            if bunker_secret:
                config.set("signing.bunker_secret", bunker_secret)
                print("  Bunker secret: saved")
            # Use relays from QR setup, not wizard defaults
            if bunker_method == 1 and setup and setup.state and setup.state.relays:
                qr_relays = setup.state.relays
                config.set("signing.nip46_relays", qr_relays)
                config.set("signing.relays", json.dumps(qr_relays))
                print(f"  Relays: {', '.join(qr_relays)}")
            # Save client nsec from QR setup
            if bunker_method == 1 and setup is not None and setup.keys is not None:
                client_nsec = setup.keys.secret_key().to_hex()
                config.set("signing.client_nsec", client_nsec)
                print("  Client keys: saved")
        else:
            print(
                f"  {YELLOW}Warning: Bunker pubkey not captured - permission requests may fail{RESET}"
            )
    else:
        config.set("signing.mode", "bot_keys")

    print(f"\n{GREEN}Setting up AI model...{RESET}")
    selected_model = select_ollama_model()
    if selected_model is None:
        print(f"{YELLOW}Using default model: granite4:1b{RESET}")
        selected_model = "granite4:1b"

    config.set("llm.model", selected_model)
    config.set("llm.tier", "dumclaw")
    config.set("privacy.shield_enabled", True)
    config.set("privacy.cloud_escalation", False)

    config.ensure_directories()
    config.save()

    print(f"\n{GREEN}✓ Configuration saved!{RESET}")
    print(f"\n{BOLD}Your Dumclaw assistant '{agent_name}' is ready!{RESET}")

    print(f"""
Summary:
  Name: {agent_name}
  Persona: {persona}
  Mode: {nostr_mode}
  Runtime: {runtime_mode}
  Npub: {npub[:20] + "..." if npub else "Not set"}
""")

    start_web = confirm("Start web interface now?", default=True)

    if start_web:
        print(f"\n{GREEN}Starting Dumclaw web interface...{RESET}")
        from dumclaw.ui.web import start_web as run_web

        run_web()
    else:
        print("""
Next steps:
  dumclaw web       - Start web interface
  dumclaw status   - Check agent status

Complete setup in browser at http://localhost:8080
""")


if __name__ == "__main__":
    import argparse
    import asyncio

    parser = argparse.ArgumentParser(description="Dumclaw Setup Wizard")
    parser.add_argument("--name", help="Assistant name")
    parser.add_argument("--force", action="store_true", help="Force reinitialize")
    parser.add_argument("--defaults", action="store_true", help="Use all default values")
    args = parser.parse_args()

    asyncio.run(_run_wizard_async(name=args.name, force=args.force, defaults=args.defaults))


def main() -> None:
    import argparse
    import asyncio

    parser = argparse.ArgumentParser(description="Dumclaw Setup Wizard")
    parser.add_argument("--name", help="Assistant name")
    parser.add_argument("--force", action="store_true", help="Force reinitialize")
    parser.add_argument("--defaults", action="store_true", help="Use all default values")
    args = parser.parse_args()

    asyncio.run(_run_wizard_async(name=args.name, force=args.force, defaults=args.defaults))
