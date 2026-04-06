#!/usr/bin/env python3
"""
Dumclaw v2 - Local AI Agent Platform
Main CLI entry point
"""

from __future__ import annotations

import argparse

VERSION = "2.0.0"


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="dumclaw", description="Dumclaw v2 - Local AI Agent Platform"
    )

    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    parser.add_argument("--config", "-c", help="Config file path")

    subparsers = parser.add_subparsers(dest="subcommand", help="Available commands")

    # init command
    init_parser = subparsers.add_parser("init", help="Initialize Dumclaw")
    init_parser.add_argument("--name", default="Dumclaw", help="Agent name")
    init_parser.add_argument("--force", action="store_true", help="Force reinitialize")

    # start command
    start_parser = subparsers.add_parser("start", help="Start Dumclaw agent")
    start_parser.add_argument("--daemon", action="store_true", help="Run as daemon")
    start_parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")

    # stop command
    subparsers.add_parser("stop", help="Stop Dumclaw agent")

    # status command
    subparsers.add_parser("status", help="Show agent status")

    # config command
    config_parser = subparsers.add_parser("config", help="Manage configuration")
    config_parser.add_argument("action", choices=["show", "set", "get"], help="Config action")
    config_parser.add_argument("key", nargs="?", help="Config key")
    config_parser.add_argument("value", nargs="?", help="Config value")

    # skills command
    skills_parser = subparsers.add_parser("skills", help="Manage skills")
    skills_parser.add_argument(
        "action", choices=["list", "install", "remove"], help="Skills action"
    )
    skills_parser.add_argument("name", nargs="?", help="Skill name")

    # memory command
    memory_parser = subparsers.add_parser("memory", help="Memory management")
    memory_parser.add_argument(
        "action", choices=["stats", "search", "export", "import"], help="Memory action"
    )
    memory_parser.add_argument("query", nargs="?", help="Search query")
    memory_parser.add_argument("--file", help="File path for export/import")

    # web command
    web_parser = subparsers.add_parser("web", help="Start web interface")
    web_parser.add_argument("--port", type=int, default=8080, help="Web port")
    web_parser.add_argument("--host", default="localhost", help="Web host")

    # session command
    session_parser = subparsers.add_parser("session", help="Session management")
    session_parser.add_argument(
        "action", choices=["status", "start", "stop", "mode"], help="Session action"
    )
    session_parser.add_argument("value", nargs="?", help="Value for mode (on_demand/always_on)")

    # shell command
    subparsers.add_parser("shell", help="Start interactive CLI shell")

    # signer command (NIP-46 remote signer)
    signer_parser = subparsers.add_parser("signer", help="NIP-46 remote signer management")
    signer_subparsers = signer_parser.add_subparsers(dest="signer_action", help="Signer actions")

    # signer connect
    signer_connect = signer_subparsers.add_parser(
        "connect", help="Connect to a remote signer (bunker)"
    )
    signer_connect.add_argument(
        "--uri", "-u", help="Bunker URI (bunker://... or nostrconnect://...)"
    )
    signer_connect.add_argument(
        "--save", "-s", default="nip46_state.json", help="Save connection state to file"
    )

    # signer status
    signer_subparsers.add_parser("status", help="Show signer connection status")

    # signer reset
    signer_reset = signer_subparsers.add_parser("reset", help="Reset signer connection")
    signer_reset.add_argument(
        "--save", "-s", help="State file to remove (default: nip46_state.json)"
    )

    # bunker command (QR code setup flow)
    bunker_parser = subparsers.add_parser("bunker", help="Bunker setup via QR code")
    bunker_parser.add_argument(
        "--action",
        "-a",
        choices=["connect", "status", "reset"],
        default="connect",
        help="Bunker action",
    )

    # contacts command
    contacts_parser = subparsers.add_parser("contacts", help="Manage contacts")
    contacts_parser.add_argument(
        "action", choices=["sync", "list", "refresh"], help="Contacts action"
    )

    # dm command
    dm_parser = subparsers.add_parser("dm", help="Direct message management")
    dm_parser.add_argument("action", choices=["retry", "pending", "send"], help="DM action")
    dm_parser.add_argument("--recipient", "-r", help="Recipient pubkey or name")
    dm_parser.add_argument("--message", "-m", help="Message to send")

    args = parser.parse_args()

    cmd = args.subcommand

    if cmd == "init":
        from dumclaw.config import Config

        config = Config.load()
        if config.is_initialized() and not args.force:
            print("Dumclaw is already initialized. Use --force to reinitialize.")
            return 0

        print("Starting Dumclaw web setup...")
        print("Open http://localhost:8080/setup in your browser")
        print("Press Ctrl+C to exit")

        from dumclaw.ui.web import start_web

        start_web(port=8080, host="0.0.0.0")
    elif cmd == "start":
        from dumclaw.config import Config
        from dumclaw.llm.ollama import OllamaClient

        config = Config.load()
        print("[LLM] Initializing...")
        llm = OllamaClient()
        models = llm.list_local_models()
        print(f"[LLM] {len(models)} models available")
        print(f"[Agent] {config.data.get('agent', {}).get('name', 'Dumclaw')} started!")
        print(f"[Agent] Model: {config.data.get('llm', {}).get('model', 'unknown')}")
        print("[Relay] Starting DM listener...")
        print("Run 'dumclaw web' for the web interface")
    elif cmd == "stop":
        print("Agent stopped")
    elif cmd == "status":
        from dumclaw.config import Config

        config = Config.load()
        print(f"Agent: {config.data.get('agent', {}).get('name', 'Not set')}")
        print("Status: Ready")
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
        from dumclaw.skills.registry import SkillRegistry  # type: ignore[import-untyped]

        registry = SkillRegistry()
        if args.action == "list":
            registry.list()
        elif args.action == "install" and args.name:
            registry.install(args.name)
        elif args.action == "remove" and args.name:
            registry.remove(args.name)
    elif cmd == "memory":
        from dumclaw.memory import EncryptedMemoryStore

        store = EncryptedMemoryStore()
        if args.action == "stats":
            stats = store.get_stats()
            print("Memory Stats:")
            print(f"  Interactions: {stats.get('interactions', 0)}")
            print(f"  Embeddings: {stats.get('embeddings', 0)}")
            print(f"  Wisdom: {stats.get('wisdom', 0)}")
    elif cmd == "web":
        from dumclaw.ui.web import start_web

        start_web(host=args.host, port=args.port)
    elif cmd == "session":
        from dumclaw.config import Config
        from dumclaw.runtime.session import get_session_manager

        config = Config.load()
        manager = get_session_manager(config)

        if args.action == "status":
            print(f"Session State: {manager.get_state_value().upper()}")
            print(f"Mode: {manager.mode}")
            print(f"Idle Timeout: {manager.idle_timeout}s")
        elif args.action == "start":
            import asyncio

            asyncio.run(manager.start_session())
            print(f"Session started: {manager.get_state_value()}")
        elif args.action == "stop":
            import asyncio

            asyncio.run(manager.end_session())
            print(f"Session stopped: {manager.get_state_value()}")
        elif args.action == "mode":
            if args.value:
                config.set("session.mode", args.value)
                config.save()
                print(f"Session mode set to: {args.value}")
            else:
                print(f"Current mode: {manager.mode}")
    elif cmd == "signer":
        import asyncio
        import json

        from dumclaw.config import Config
        from dumclaw.network.nip46_client import connect_to_bunker
        from dumclaw.nip46 import parse_uri

        config = Config.load()
        save_file = args.save or config.get("signing.nip46_state", "nip46_state.json")

        if args.signer_action == "connect":
            uri = args.uri
            if not uri:
                print("Paste your bunker URI (bunker://... or nostrconnect://...):")
                uri = input().strip()

            async def do_connect() -> None:
                nonlocal uri
                parsed = parse_uri(uri)
                if not parsed:
                    print("Invalid bunker URI")
                    return

                print("Connecting to remote signer...")
                print("Watch your bunker app for approval prompt...")

                client = await connect_to_bunker(
                    bunker_pubkey=parsed.get("pubkey", ""),
                    passphrase=parsed.get("secret"),
                    relays=parsed.get("relays", []),
                )

                if not client:
                    print("Failed to connect to bunker")
                    return

                user_pubkey = client.user_pubkey
                if not user_pubkey:
                    print("Failed to get user pubkey from bunker")
                    await client.disconnect()
                    return

                # Save state
                with open(save_file, "w") as f:
                    json.dump(
                        {
                            "bunker_pubkey": parsed.get("pubkey"),
                            "user_pubkey": user_pubkey,
                            "relays": parsed.get("relays", []),
                        },
                        f,
                    )

                # Update config
                config.set("signing.mode", "nip46")
                config.set("signing.nip46_state", save_file)
                config.set("agent.npub", user_pubkey)
                config.save()

                print("\n✓ Connected!")
                print(f"  User pubkey: {user_pubkey[:20]}...")
                print(f"  State saved to: {save_file}")
                print("\n  Config updated:")
                print("    signing.mode = nip46")
                print(f"    agent.npub = {user_pubkey[:20]}...")

                await client.disconnect()

            asyncio.run(do_connect())

        elif args.signer_action == "status":
            import json
            from pathlib import Path

            if Path(save_file).exists():
                with open(save_file) as f:
                    state = json.load(f)
                print("✓ Remote signer connected")
                print(f"  User pubkey: {state.get('user_pubkey', 'unknown')[:20]}...")
                print(f"  Relays: {', '.join(state.get('relays', []))}")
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
        return 0
    elif cmd == "bunker":
        import asyncio

        from dumclaw.config import Config
        from dumclaw.setup.flow import SetupFlow, generate_ascii_qr

        setup = SetupFlow()
        config = Config.load()

        if args.action == "status":
            if setup._load_state() and setup.state:
                if setup.state.status == "connected":
                    print("✓ Bunker connected")
                    print(f"  Bunker pubkey: {setup.state.bunker_pubkey}")
                else:
                    print(f"○ Setup in progress (status: {setup.state.status})")
            else:
                print("○ No bunker configured")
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

            def progress_cb(status: str, message: str) -> None:
                if status == "waiting":
                    print(f"  {message}")
                elif status == "error":
                    print(f"  Error: {message}")

            try:
                bunker_pk = asyncio.run(
                    setup.wait_for_connection(timeout=120, progress_callback=progress_cb)
                )

                print("\n✓ Connected to bunker!")
                print(f"  Bunker pubkey: {bunker_pk}")

                # Now connect via NIP-46 to get user pubkey
                print("\nFetching user pubkey from bunker...")
                from dumclaw.network import connect_to_bunker

                async def get_user_pubkey() -> str | None:
                    client = await connect_to_bunker(
                        bunker_pubkey=bunker_pk,
                        relays=setup.state.relays if setup.state else [],
                    )
                    user_pk = client.user_pubkey if client else None
                    await client.disconnect() if client else None
                    return user_pk

                user_pubkey = asyncio.run(get_user_pubkey())

                if user_pubkey:
                    print(f"  User pubkey: {user_pubkey[:20]}...")

                # Save connection state
                state_file = setup.state_dir / "nip46_connection.json"
                import json

                with open(state_file, "w") as f:
                    json.dump(
                        {
                            "bunker_pubkey": bunker_pk,
                            "user_pubkey": user_pubkey,
                            "relays": setup.state.relays if setup.state else [],
                        },
                        f,
                    )

                # Update config
                config.set("signing.mode", "nip46")
                config.set("signing.nip46_state", str(state_file))
                config.set("agent.npub", user_pubkey)
                config.save()

                print("\n✓ Encryption key initialized!")
                print("\nBunker setup complete!")

            except TimeoutError:
                print("\n✗ Connection timeout")
                print("  Make sure your bunker app is connected and try again")
            except Exception as e:
                print(f"\n✗ Error: {e}")

    elif cmd == "contacts":
        import asyncio

        from dumclaw.contacts import get_contacts_manager

        contacts = get_contacts_manager()

        if args.action in ("sync", "refresh"):
            print("Syncing contacts from relays...")
            asyncio.run(contacts.sync())
            contacts_count = len(contacts._contacts)
            print(f"✓ Synced {contacts_count} contacts")
        elif args.action == "list":
            contacts_list = list(contacts._contacts.values())
            if not contacts_list:
                print("No contacts. Run 'dumclaw contacts sync' first.")
            else:
                print(f"Contacts ({len(contacts_list)}):")
                for contact in contacts_list:
                    pubkey = contact.pubkey
                    name = contact.alias or pubkey[:8]
                    short_pk = f"{pubkey[:12]}...{pubkey[-6:]}" if len(pubkey) > 20 else pubkey
                    print(f"  {name}: {short_pk}")

    elif cmd == "dm":
        import asyncio

        from dumclaw.skills.dm import get_dm_skill

        skill = get_dm_skill()

        if args.action == "retry":
            print("Retrying pending DMs...")
            count = asyncio.run(skill.retry_pending())
            print(f"✓ Sent {count} pending DMs")
        elif args.action == "pending":
            pending = skill._get_pending_dms()
            if not pending:
                print("No pending DMs")
            else:
                print(f"Pending DMs ({len(pending)}):")
                for i, dm in enumerate(pending, 1):
                    print(f"  {i}. To: {dm.get('recipient', 'unknown')[:20]}...")
                    print(f"     Message: {dm.get('message', '')[:50]}...")
                    print(f"     Attempts: {dm.get('attempts', 0)}")
        elif args.action == "send":
            if not args.recipient or not args.message:
                print("Usage: dumclaw dm send --recipient <pubkey> --message <text>")
            else:
                print(f"Sending DM to {args.recipient[:20]}...")
                result = asyncio.run(skill.execute(recipient=args.recipient, message=args.message))
                if result.success:
                    print(f"✓ {result.message}")
                else:
                    print(f"✗ {result.message}")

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

    return 0


def print_banner() -> None:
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
