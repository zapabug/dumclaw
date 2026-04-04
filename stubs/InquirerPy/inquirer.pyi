"""InquirerPy.inquirer stub for type checking."""

from typing import Any

class _ConfirmPrompt:
    def execute(self) -> bool: ...

def confirm(
    message: str,
    default: bool = False,
    qmark: str = "?",
    **kwargs: Any,
) -> _ConfirmPrompt: ...

class _SelectPrompt:
    def execute(self) -> Any: ...

def select(
    message: str,
    choices: list[Any],
    default: Any = None,
    pointer: str = "❯ ",
    qmark: str = "?",
    border: bool = True,
    cycle: bool = True,
    **kwargs: Any,
) -> _SelectPrompt: ...
