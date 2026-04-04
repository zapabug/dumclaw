"""Dumclaw CLI Shell - Interactive terminal interface."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

try:
    import readline

    HAS_READLINE = True
except ImportError:
    HAS_READLINE = False


GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"


def get_input(prompt: str) -> str:
    try:
        return input(prompt) or ""
    except (EOFError, KeyboardInterrupt):
        return ""


def setup_readline(history_file: str = "~/.dumclaw/shell_history") -> None:
    """Setup readline with history."""
    if not HAS_READLINE:
        return

    import os

    history_path = os.path.expanduser(history_file)
    os.makedirs(os.path.dirname(history_path), exist_ok=True)

    try:
        readline.read_history_file(history_path)
    except FileNotFoundError:
        pass

    readline.set_history_length(1000)


def save_history(history_file: str = "~/.dumclaw/shell_history") -> None:
    """Save readline history."""
    if not HAS_READLINE:
        return

    import os

    history_path = os.path.expanduser(history_file)
    try:
        readline.write_history_file(history_path)
    except Exception:
        pass


class CLICommands:
    """Built-in shell commands."""

    COMMANDS = {
        "exit": "Exit the shell",
        "quit": "Exit the shell",
        "help": "Show this help message",
        "clear": "Clear the screen",
        "skills": "List available skills",
        "status": "Show agent status",
        "mode": "Show current runtime mode",
    }

    @classmethod
    def is_command(cls, text: str) -> bool:
        return text.strip().lower() in cls.COMMANDS

    @classmethod
    def execute(cls, command: str, agent: Any = None) -> str | None:
        cmd = command.strip().lower()

        if cmd in ("exit", "quit"):
            return None

        if cmd == "help":
            lines = ["Available commands:"]
            for name, desc in cls.COMMANDS.items():
                lines.append(f"  {name:12} - {desc}")
            return "\n".join(lines)

        if cmd == "clear":
            print("\033[2J\033[H", end="")
            return ""

        if cmd == "skills":
            from dumclaw.skills import get_skills_for_runtime

            skills = get_skills_for_runtime()
            lines = ["Available skills:"]
            for skill in skills:
                lines.append(f"  {skill.name:20} - {skill.description[:50]}")
            return "\n".join(lines)

        if cmd == "status" and agent:
            from dumclaw.config import Config

            config = Config.load()
            name = config.get("agent.name", "Dumclaw")
            runtime_mode = config.get("runtime.mode", "cli")
            llm_model = config.get("llm.model", "unknown")
            return f"""
Status:
  Name: {name}
  Mode: {runtime_mode}
  LLM: {llm_model}
"""

        if cmd == "mode":
            from dumclaw.config import is_cli_mode, is_nostr_mode

            if is_nostr_mode():
                return "Runtime mode: Nostr (full features)"
            elif is_cli_mode():
                return "Runtime mode: CLI (local only)"
            return "Runtime mode: unknown"

        return ""


async def run_shell(
    agent: Any = None,
    on_response: Callable[[str], None] | None = None,
) -> None:
    """Run the interactive CLI shell."""
    setup_readline()

    from dumclaw.config import Config

    config = Config.load()
    name = config.get("agent.name", "Dumclaw")

    print(f"""
{BOLD}Welcome to {name}!{RESET}
Type 'help' for available commands, 'exit' to quit.
""")

    if agent is None:
        try:
            llm = await _init_llm()
            if llm is None:
                print(f"{RED}Error: Could not connect to Ollama.{RESET}")
                print("Make sure Ollama is running: ollama serve")
                return
            agent = _create_agent(config, llm)
        except Exception as e:
            print(f"{RED}Error initializing agent: {e}{RESET}")
            return

    while True:
        try:
            user_input = get_input(f"{GREEN}>{RESET} ")
            if not user_input.strip():
                continue

            if CLICommands.is_command(user_input):
                result = CLICommands.execute(user_input, agent)
                if result is None:
                    break
                if result:
                    print(result)
                continue

            try:
                response = await agent.chat(user_input)
                if on_response:
                    on_response(response)
                print(response)

            except KeyboardInterrupt:
                print("\n(Use 'exit' to quit)")
                continue
            except Exception as e:
                print(f"{RED}Error: {e}{RESET}")

        except KeyboardInterrupt:
            print("\nGoodbye!")
            break
        except EOFError:
            break

    save_history()
    print("Exiting shell...")


async def _init_llm() -> Any | None:
    """Initialize LLM client."""
    try:
        from dumclaw.llm.ollama import OllamaClient

        llm = OllamaClient()
        models = llm.list_local_models()
        if not models:
            return None
        return llm
    except Exception:
        return None


def _create_agent(config: Any, llm: Any) -> Any:
    """Create agent instance."""
    from dumclaw.runtime.agent import DumclawAgent

    return DumclawAgent(config=config, llm_client=llm)


def start_shell() -> None:
    """Entry point for dumclaw shell command."""
    try:
        asyncio.run(run_shell())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    start_shell()
