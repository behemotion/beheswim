"""Sudo command for Swim CLI.

Implements `swim -s <target>` to update sudo passwords.
"""

from __future__ import annotations

import click

from swim.core.config import load_config
from swim.core.keyring_manager import set_sudo_credential
from swim.core.resolver import find_server, parse_target
from swim.ui import error, info, prompt_password, success


def update_sudo_password(target_str: str) -> bool:
    """Update sudo password for a server.

    Args:
        target_str: Target string (alias or user@alias or user@alias@project)

    Returns:
        True if successful, False otherwise.
    """
    config = load_config()
    parsed = parse_target(target_str)

    # Find the server
    result = find_server(config, parsed)

    if result is None:
        error(f"Server not found: {parsed.alias}")
        return False

    project, server = result

    # Determine user
    user = parsed.user if parsed.user else server.user

    info(f"Updating sudo password for {user}@{server.alias}")

    # Prompt for password
    password = prompt_password("Sudo password")

    # Store in keyring
    set_sudo_credential(project.name, server.alias, user, password)

    success(f"Sudo password updated for {user}@{server.alias}")
    return True


@click.command("sudo")
@click.argument("target")
@click.pass_context
def sudo_cmd(ctx: click.Context, target: str) -> None:
    """Update sudo password for a server.

    TARGET is the server alias (e.g., web-01, user@web-01).
    """
    if not update_sudo_password(target):
        ctx.exit(1)
