"""Update command for Swim CLI.

Implements `swim update` to fetch and cache plugin commands from swims servers.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import click

from swim.core.config import (
    CachedCommand,
    CachedCommandArg,
    Config,
    HostCache,
    load_config,
    resolve_swims_port,
    save_config,
)
from swim.core.resolver import resolve_targets
from swim.core.swims_client import SwimsClient, SwimsClientError
from swim.ui import console, error, info, success, swims_error, warning


def _fetch_commands(host: str, address: str, port: int = 8018) -> tuple[list[dict[str, Any]], list[str]]:
    """Fetch commands from a swims host.

    Args:
        host: Host alias for display.
        address: Host address.
        port: swims HTTP port.

    Returns:
        Tuple of (commands list, plugins list).
    """
    client = SwimsClient(host=address, port=port)

    try:
        commands_response = client.list_commands()
        plugins_response = client.list_plugins()

        commands = commands_response.get("commands", [])
        plugins = [p.get("name", "") for p in plugins_response.get("plugins", [])]

        return commands, plugins
    except SwimsClientError as e:
        swims_error(f"Failed to fetch from {host} ({address})", e)
        return [], []


def _cache_commands(
    config: Config, hostname: str, commands: list[dict[str, Any]], plugins: list[str]
) -> int:
    """Cache commands for a host.

    Args:
        config: Configuration to update.
        hostname: Host identifier.
        commands: Commands to cache.
        plugins: Plugin names.

    Returns:
        Number of commands cached.
    """
    cached_commands: dict[str, CachedCommand] = {}

    for cmd in commands:
        plugin_name = cmd.get("plugin", "")
        command_name = cmd.get("command", "")
        key = f"{plugin_name}:{command_name}"

        args = [
            CachedCommandArg(
                name=arg.get("name", ""),
                type=arg.get("type", "string"),
                required=arg.get("required", True),
                default=arg.get("default"),
                description=arg.get("description", ""),
                choices=arg.get("choices", []),
            )
            for arg in cmd.get("arguments", [])
        ]

        cached_commands[key] = CachedCommand(
            plugin_name=plugin_name,
            command_name=command_name,
            description=cmd.get("description", ""),
            arguments=args,
            last_updated=datetime.now(),
        )

    config.hosts[hostname] = HostCache(
        hostname=hostname,
        commands=cached_commands,
        plugins=plugins,
        last_updated=datetime.now(),
    )

    return len(cached_commands)


@click.command("update")
@click.argument("target", required=False)
@click.option("-a", "--all", "update_all", is_flag=True, help="Update all configured hosts.")
def update_cmd(target: str | None, update_all: bool) -> None:
    """Fetch and cache plugin commands from swims servers.

    Updates the local command cache by fetching available commands
    from remote swims servers. This enables tab completion and
    command validation.

    \\b
    Examples:
      swim update web01           Update commands from 'web01' server
      swim update production      Update all servers in 'production' project
      swim update web01@prod      Update 'web01' in 'prod' project
      swim update --all           Update all configured servers
    """
    config = load_config()

    if update_all:
        # Update all servers in all projects
        servers = [
            (server.alias, server.address, resolve_swims_port(server, config))
            for project in config.projects.values()
            for server in project.servers.values()
        ]
        if not servers:
            info("No servers configured. Use 'swim add <alias>' to add a server.")
            return
    elif target:
        resolved = resolve_targets(target, config)
        if not resolved:
            error(f"No servers found for target: {target}")
            raise click.exceptions.Exit(1)
        servers = [
            (server.alias, server.address, resolve_swims_port(server, config))
            for _, server in resolved
        ]
    else:
        error("Please specify a target or use --all to update all servers")
        raise click.exceptions.Exit(1)

    info(f"Updating commands from {len(servers)} server(s)...")

    total_commands = 0
    updated_hosts = 0

    for alias, address, swims_port in servers:
        commands, plugins = _fetch_commands(alias, address, swims_port)
        if commands or plugins:
            count = _cache_commands(config, address, commands, plugins)
            total_commands += count
            updated_hosts += 1
            console.print(f"  [green]✓[/green] {alias}: {count} commands, {len(plugins)} plugins")
        else:
            console.print(f"  [dim]○[/dim] {alias}: no response or no commands")

    if updated_hosts > 0:
        save_config(config)
        success(f"Updated {total_commands} commands from {updated_hosts} host(s)")
    else:
        warning("No hosts were updated")
