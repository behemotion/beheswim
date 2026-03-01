"""Centralized UI styling for Swim CLI.

All terminal output must go through this module to ensure consistent styling
per Constitution I (Modular Architecture) and Constitution III (CLI-Centric Design).
"""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.theme import Theme

# Swim theme following the specification
SWIM_THEME = Theme({
    "prompt": "bold white",
    "header": "bold cyan",
    "success": "bold green",
    "error": "bold red",
    "warning": "yellow",
})

# Global console instance with Swim theme
console = Console(theme=SWIM_THEME)


def header(text: str) -> None:
    """Print a styled header panel.

    Args:
        text: The header text to display.
    """
    console.print(Panel(text, style="header", border_style="cyan"))


def success(message: str) -> None:
    """Print a success message with checkmark.

    Args:
        message: The success message to display.
    """
    console.print(f"[success]\u2714[/success] {message}")


def error(message: str) -> None:
    """Print an error message with X mark.

    Args:
        message: The error message to display.
    """
    console.print(f"[error]\u2716[/error] {message}")


def warning(message: str) -> None:
    """Print a warning message with warning symbol.

    Args:
        message: The warning message to display.
    """
    console.print(f"[warning]\u26a0[/warning]  {message}")


def info(message: str) -> None:
    """Print an informational message.

    Args:
        message: The info message to display.
    """
    console.print(message)


def prompt_text(message: str) -> str:
    """Prompt the user for text input.

    Args:
        message: The prompt message.

    Returns:
        The user's input.
    """
    from rich.prompt import Prompt
    return Prompt.ask(f"[prompt]{message}[/prompt]")


def prompt_password(message: str) -> str:
    """Prompt the user for password input (no echo).

    Args:
        message: The prompt message.

    Returns:
        The user's password input.
    """
    import getpass
    console.print(f"[prompt]{message}[/prompt]: ", end="")
    return getpass.getpass("")


def swims_error(context: str, e: Exception) -> None:
    """Display a swims connection or execution error consistently.

    Args:
        context: What was being attempted (e.g., "fetching commands from web01 (192.168.88.56)").
        e: The exception that occurred.
    """
    warning(f"{context}: {e}")


def confirm(message: str, default: bool = False) -> bool:
    """Prompt the user for yes/no confirmation.

    Args:
        message: The confirmation message.
        default: Default value if user presses Enter.

    Returns:
        True if user confirms, False otherwise.
    """
    from rich.prompt import Confirm
    return Confirm.ask(f"[prompt]{message}[/prompt]", default=default)
