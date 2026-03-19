"""CLI commands for Swim.

This module registers all commands with the main CLI group.
"""

from __future__ import annotations

import click

from swim.commands.add import add
from swim.commands.config import config_cmd
from swim.commands.deploy import deploy_cmd
from swim.commands.execute import execute_cmd
from swim.commands.health import health_cmd
from swim.commands.list import list_cmd
from swim.commands.plugin import plugin_cmd
from swim.commands.remove import remove_cmd
from swim.commands.tls_generate import tls_generate_cmd
from swim.commands.update import update_cmd
from swim.commands.version import version_cmd

__all__ = [
    "register_commands",
    "add",
    "config_cmd",
    "deploy_cmd",
    "execute_cmd",
    "health_cmd",
    "list_cmd",
    "plugin_cmd",
    "remove_cmd",
    "update_cmd",
    "version_cmd",
    "tls_generate_cmd",
]


def register_commands(cli: click.Group) -> None:
    """Register all commands with the CLI group.

    Args:
        cli: The main Click group to register commands with.
    """
    cli.add_command(add)
    cli.add_command(config_cmd)
    cli.add_command(deploy_cmd)
    cli.add_command(execute_cmd)
    cli.add_command(health_cmd)
    cli.add_command(list_cmd)
    cli.add_command(plugin_cmd)
    cli.add_command(remove_cmd)
    cli.add_command(update_cmd)
    cli.add_command(version_cmd)
    cli.add_command(tls_generate_cmd)
