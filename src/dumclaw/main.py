#!/usr/bin/env python3
"""
Dumclaw v2 - Local AI Agent Platform
Main CLI entry point
"""

import argparse
import sys
import os
from pathlib import Path

VERSION = "2.0.0"

def setup_interactive_stdin():
    """
    Ensure stdin is a proper TTY for interactive prompts.
    Reopens stdin from /dev/tty if stdin is not a TTY.
    This prevents issues when commands are piped via curl | sh or similar.
    """
    if not sys.stdin.isatty():
        try:
            sys.stdin = open("/dev/tty", "r")
            return True
        except (OSError, IOError):
            print("Warning: No TTY detected. Interactive prompts may not work correctly.")
            print("If prompts seem to skip, try running in a proper terminal.")
            return False
    return True

# Ensure interactive stdin before any prompts
setup_interactive_stdin()

def main():
    parser = argparse.ArgumentParser(
        prog="dumclaw",
        description="Dumclaw v2 - Local AI Agent Platform"
    )
    
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    parser.add_argument("--config", "-c", help="Config file path")
    
    subparsers = parser.add_subparsers(dest="subcommand", help="Available commands")
    
    # init command
    init_parser = subparsers.add_parser("init", help="Initialize Dumclaw")
    init_parser.add_argument("--name", default="Gerald", help="Agent name")
    init_parser.add_argument("--force", action="store_true", help="Force reinitialize")
    
    # start command
    start_parser = subparsers.add_parser("start", help="Start Dumclaw agent")
    start_parser.add_argument("--daemon", action="store_true", help="Run as daemon")
    start_parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    
    # stop command
    subparsers.add_parser("stop", help="Stop Dumclaw agent")
    
    # status command
    status_parser = subparsers.add_parser("status", help="Show agent status")
    
    # config command
    config_parser = subparsers.add_parser("config", help="Manage configuration")
    config_parser.add_argument("action", choices=["show", "set", "get"], help="Config action")
    config_parser.add_argument("key", nargs="?", help="Config key")
    config_parser.add_argument("value", nargs="?", help="Config value")
    
    # skills command
    skills_parser = subparsers.add_parser("skills", help="Manage skills")
    skills_parser.add_argument("action", choices=["list", "install", "remove"], help="Skills action")
    skills_parser.add_argument("name", nargs="?", help="Skill name")
    
    # memory command
    memory_parser = subparsers.add_parser("memory", help="Memory management")
    memory_parser.add_argument("action", choices=["stats", "search", "export", "import"], help="Memory action")
    memory_parser.add_argument("query", nargs="?", help="Search query")
    memory_parser.add_argument("--file", help="File path for export/import")
    
    # web command
    web_parser = subparsers.add_parser("web", help="Start web interface")
    web_parser.add_argument("--port", type=int, default=8080, help="Web port")
    web_parser.add_argument("--host", default="localhost", help="Web host")
    
    # signer command (NIP-46 remote signer)
    signer_parser = subparsers.add_parser("signer", help="NIP-46 remote signer management")
    signer_subparsers = signer_parser.add_subparsers(dest="signer_action", help="Signer actions")
    
    # signer connect
    signer_connect = signer_subparsers.add_parser("connect", help="Connect to a remote signer (bunker)")
    signer_connect.add_argument("--uri", "-u", help="Bunker URI (bunker://... or nostrconnect://...)")
    signer_connect.add_argument("--save", "-s", default="nip46_state.json", help="Save connection state to file")
    
    # signer status
    signer_subparsers.add_parser("status", help="Show signer connection status")
    
    # signer reset
    signer_reset = signer_subparsers.add_parser("reset", help="Reset signer connection")
    signer_reset.add_argument("--save", "-s", help="State file to remove (default: nip46_state.json)")
    
    # bunker command (QR code setup flow)
    bunker_parser = subparsers.add_parser("bunker", help="Bunker setup via QR code")
    bunker_parser.add_argument("--action", "-a", choices=["connect", "status", "reset"], default="connect", help="Bunker action")
    
    args = parser.parse_args()
    
    cmd = args.subcommand
    
    if cmd == "init":
        from dumclaw.onboarding.wizard import run_wizard
        run_wizard(name=args.name, force=args.force)
    elif cmd == "start":
        from dumclaw.runtime.agent import start_agent
        start_agent(daemon=args.daemon, verbose=args.verbose)
    elif cmd == "stop":
        from dumclaw.runtime.agent import stop_agent
        stop_agent()
    elif cmd == "status":
        from dumclaw.runtime.agent import show_status
        show_status()
    elif cmd == "config":
        from dumclaw.config import Config
        cfg = Config.load(args.config)
        if args.action == "show":
            cfg.show()
        elif args.action == "get" and args.key:
            print(cfg.get(args.key))
        elif args.action == "set" and args.key and args.value:
            cfg.set(args.key, args.value)
            cfg.save()
    elif cmd == "skills":
        from dumclaw.skills.registry import SkillRegistry
        registry = SkillRegistry()
        if args.action == "list":
            registry.list()
        elif args.action == "install" and args.name:
            registry.install(args.name)
        elif args.action == "remove" and args.name:
            registry.remove(args.name)
    elif cmd == "memory":
        from dumclaw.memory.database import MemoryDB
        db = MemoryDB()
        if args.action == "stats":
            db.show_stats()
        elif args.action == "search" and args.query:
            db.search(args.query)
        elif args.action == "export" and args.file:
            db.export(args.file)
        elif args.action == "import" and args.file:
            db.import_data(args.file)
    elif cmd == "web":
        from dumclaw.ui.web import start_web
        start_web(host=args.host, port=args.port)
    elif cmd == "signer":
        from dumclaw.network.nip46 import Nip46Signer
        import asyncio
        from dumclaw.config import Config
        
        config = Config.load()
        save_file = args.save or config.get("signing.nip46_state", "nip46_state.json")
        
        if args.signer_action == "connect":
            uri = args.uri
            if not uri:
                print("Paste your bunker URI (bunker://... or nostrconnect://...):")
                uri = input().strip()
            
            async def do_connect():
                signer = Nip46Signer()
                print("Connecting to remote signer...")
                print("Watch your wallet for approval prompt...")
                
                if uri.startswith("bunker://"):
                    await signer.connect_uri(uri)
                else:
                    await signer.connect_uri(uri)
                
                signer.save(save_file)
                
                # Update config
                config.set("signing.mode", "nip46")
                config.set("signing.nip46_state", save_file)
                config.set("agent.npub", signer.user_pubkey)
                config.save()
                
                print(f"\n✓ Connected!")
                print(f"  User pubkey: {signer.user_pubkey}")
                print(f"  State saved to: {save_file}")
                print(f"\n  Config updated:")
                print(f"    signing.mode = nip46")
                print(f"    agent.npub = {signer.user_pubkey[:20]}...")
                return signer
            
            signer = asyncio.run(do_connect())
            
        elif args.signer_action == "status":
            from pathlib import Path
            if Path(save_file).exists():
                signer = Nip46Signer.load(save_file)
                print(f"✓ Remote signer connected")
                print(f"  User pubkey: {signer.user_pubkey}")
                print(f"  Client PK: {signer.client_pubkey[:20]}...")
                print(f"  Relays: {', '.join(signer.relays)}")
            else:
                print(f"✗ No saved connection found ({save_file})")
                print("  Run 'dumclaw signer connect' to set up")
        
        elif args.signer_action == "reset":
            from pathlib import Path
            if Path(save_file).exists():
                Path(save_file).unlink()
                print(f"✓ Connection state removed: {save_file}")
            else:
                print(f"No connection state found: {save_file}")
    elif cmd == "shell":
        from dumclaw.ui.shell import start_shell
        start_shell()
    elif cmd == "bunker":
        from dumclaw.setup.flow import SetupFlow, generate_ascii_qr
        from dumclaw.config import Config
        import asyncio
        
        setup = SetupFlow()
        config = Config.load()
        
        if args.action == "status":
            if setup._load_state():
                if setup.state.status == "connected":
                    print(f"✓ Bunker connected")
                    print(f"  Bunker pubkey: {setup.state.bunker_pubkey}")
                else:
                    print(f"○ Setup in progress (status: {setup.state.status})")
            else:
                print(f"○ No bunker configured")
                print("  Run 'dumclaw bunker connect' to set up")
        
        elif args.action == "reset":
            setup.clear()
            print("✓ Bunker setup cleared")
        
        elif args.action == "connect":
            print("Generating connection QR code...")
            qr_data = setup.generate_qr_data()
            uri = qr_data["uri"]
            
            print(generate_ascii_qr(uri))
            
            print("\nWaiting for bunker to connect...")
            print("(Make sure your bunker app is open and connected to the same relays)\n")
            
            def progress_cb(status, message):
                if status == "waiting":
                    print(f"  {message}")
                elif status == "error":
                    print(f"  Error: {message}")
            
            try:
                bunker_pk = asyncio.run(setup.wait_for_connection(
                    timeout=120,
                    progress_callback=progress_cb
                ))
                
                print(f"\n✓ Connected to bunker!")
                print(f"  Bunker pubkey: {bunker_pk}")
                
                # Now initialize the encryption key
                print("\nInitializing encryption key in bunker...")
                from dumclaw.network.nip46 import Nip46Signer
                
                signer = Nip46Signer()
                signer._keys = setup.keys
                signer._remote_pubkey = bunker_pk
                signer._connected = True
                signer.relays = setup.state.relays
                
                key = asyncio.run(signer.set_encryption_key())
                
                signer.save(str(setup.state_dir / "nip46_connection.json"))
                
                # Update config
                config.set("signing.mode", "nip46")
                config.set("signing.nip46_state", str(setup.state_dir / "nip46_connection.json"))
                config.save()
                
                print(f"\n✓ Encryption key initialized!")
                print(f"\nBunker setup complete!")
                
            except TimeoutError:
                print("\n✗ Connection timeout")
                print("  Make sure your bunker app is connected and try again")
            except Exception as e:
                print(f"\n✗ Error: {e}")
    
    else:
        print_banner()
        print("Usage: dumclaw <command> [options]")
        print()
        print("Commands:")
        print("  init       Initialize Dumclaw agent")
        print("  start      Start the agent")
        print("  stop       Stop the agent")
        print("  status     Show agent status")
        print("  config     Manage configuration")
        print("  skills     Manage skills")
        print("  memory     Memory management")
        print("  signer     NIP-46 remote signer management")
        print("  bunker     Bunker setup via QR code")
        print("  web        Start web interface")
        print("  shell      Start interactive shell")
        print()
        print("Run 'dumclaw <command> --help' for more info")

def print_banner():
    print(f"""
    ██████╗  ██████╗  ██████╗ ███╗   ███╗    ██╗███╗   ██╗
    ██╔══██╗██╔════╝ ██╔═══██╗████╗ ████║   ███████║████╗ ███║
    ██████╔╝██║  ███╗██║   ██║██╔████╔██║   ╚════██║██╔████╔██║
    ██╔═══╝ ██║   ██║██║   ██║██║╚██╔╝██║      ██╔╝██║╚██╔╝██║
    ██║     ╚██████╔╝╚██████╔╝██║ ╚═╝ ██║      ██║ ██║ ╚═╝ ██║
    ╚═╝      ╚═════╝  ╚═════╝ ╚═╝     ╚═╝      ╚═╝ ╚═╝     ╚═╝
    
    v{VERSION} - Local AI Platform
    """)

if __name__ == "__main__":
    main()
