"""Remove command for Swim CLI.

Implements `swim remove` to delete servers and projects
with confirmation prompts and cascade delete of credentials.
"""

from __future__ import annotations

import contextlib

import click

from swim.core.config import load_config, save_config
from swim.core.keyring_manager import delete_credential, delete_sudo_credential
from swim.core.resolver import find_server, parse_target
from swim.ui import confirm, error, info, success, warning


def remove_server_credentials(project_name: str, alias: str, user: str) -> None:
    """Remove all credentials for a server.

    Args:
        project_name: The project name.
        alias: The server alias.
        user: The username.
    """
    # Remove SSH credential (may not exist)
    with contextlib.suppress(Exception):
        delete_credential(project_name, alias, user)

    # Remove sudo credential (may not exist)
    with contextlib.suppress(Exception):
        delete_sudo_credential(project_name, alias, user)


def remove_server(alias: str, force: bool = False) -> bool | None:
    """Remove a server from the configuration.

    Args:
        alias: The server alias to remove.
        force: If True, skip confirmation prompt.

    Returns:
        True if server was removed, None if user cancelled, False on error.
    """
    config = load_config()
    parsed = parse_target(alias)

    # Find the server
    result = find_server(config, parsed)

    if result is None:
        error(f"Server not found: {parsed.alias}")
        return False

    project, server = result

    # Confirm removal
    if not force and not confirm(f"Remove server '{server.alias}' from project '{project.name}'?"):
        info("Removal cancelled")
        return None

    # Remove credentials
    remove_server_credentials(project.name, server.alias, server.user)

    # Remove from config
    del project.servers[server.alias]
    save_config(config)

    success(f"Server '{server.alias}' removed from project '{project.name}'")
    return True


def remove_project(name: str, force: bool = False) -> bool | None:
    """Remove a project and all its servers.

    Args:
        name: The project name to remove.
        force: If True, skip confirmation prompt.

    Returns:
        True if project was removed, None if user cancelled, False on error.
    """
    config = load_config()

    if name not in config.projects:
        error(f"Project not found: {name}")
        return False

    project = config.projects[name]
    server_count = len(project.servers)

    # Confirm removal with warning about servers
    if not force:
        if server_count > 0:
            warning(f"Project '{name}' contains {server_count} server(s) that will be deleted")

        if not confirm(f"Remove project '{name}' and all its servers?"):
            info("Removal cancelled")
            return None

    # Remove credentials for all servers
    for alias, server in project.servers.items():
        remove_server_credentials(name, alias, server.user)

    # Remove project from config
    del config.projects[name]
    save_config(config)

    success(f"Project '{name}' and {server_count} server(s) removed")
    return True


@click.command("remove")
@click.argument("target")
@click.option("-p", "--project", is_flag=True, help="Remove a project (and all its servers)")
@click.option("-f", "--force", is_flag=True, help="Skip confirmation prompt")
@click.pass_context
def remove_cmd(ctx: click.Context, target: str, project: bool, force: bool) -> None:
    """Remove a server or project.

    TARGET is the server alias or project name to remove.

    Use -p/--project to remove a project (and all its servers).
    Use -f/--force to skip the confirmation prompt.
    """
    if project:
        if remove_project(target, force) is False:
            ctx.exit(1)
    else:
        if remove_server(target, force) is False:
            ctx.exit(1)
