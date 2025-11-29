"""CLI commands for Swim.

This module registers all commands with the main CLI group.
"""

from __future__ import annotations

import click

from swim.commands.add import add, init
from swim.commands.connect import connect
from swim.commands.list import list_cmd
from swim.commands.remove import remove_cmd

__all__ = ["register_commands", "connect", "add", "init", "list_cmd", "remove_cmd"]


def register_commands(cli: click.Group) -> None:
    """Register all commands with the CLI group.

    Args:
        cli: The main Click group to register commands with.
    """
    cli.add_command(connect)
    cli.add_command(add)
    cli.add_command(init)
    cli.add_command(list_cmd)
    cli.add_command(remove_cmd)
