"""Execute command for Swim CLI.

Implements remote plugin command execution via swims API.
"""

from __future__ import annotations

import json
from typing import Any

import click

from swim.core.config import EXEC_HTTP_TIMEOUT, load_config, resolve_swims_port
from swim.core.resolver import resolve_ambiguous_target
from swim.core.swims_client import SwimsClient, SwimsClientError
from swim.ui import console, error, success, swims_error


def parse_plugin_command(cmd_str: str) -> tuple[str, str]:
    """Parse plugin:command string.

    Args:
        cmd_str: Command string in "plugin:command" format.

    Returns:
        Tuple of (plugin_name, command_name).

    Raises:
        ValueError: If format is invalid.
    """
    parts = cmd_str.split(":")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError(f"Invalid command format: {cmd_str}. Use plugin:command")

    return parts[0], parts[1]


def parse_arguments(args: tuple[str, ...] | list[str]) -> dict[str, Any]:
    """Parse command-line arguments into a dictionary.

    Supports:
    - --key=value: Key-value pairs
    - --flag: Boolean flags
    - positional: Collected as _positional list

    Args:
        args: Argument strings.

    Returns:
        Dictionary of parsed arguments.
    """
    result: dict[str, Any] = {}
    positional: list[str] = []

    for arg in args:
        if arg.startswith("--"):
            if "=" in arg:
                key, value = arg[2:].split("=", 1)
                result[key] = value
            else:
                key = arg[2:]
                result[key] = True
        elif "=" in arg and not arg.startswith("-"):
            key, value = arg.split("=", 1)
            result[key] = value
        else:
            positional.append(arg)

    if positional:
        result["_positional"] = positional

    return result


@click.command("exec", context_settings={"ignore_unknown_options": True, "allow_extra_args": True})
@click.argument("target")
@click.argument("command")
@click.argument("args", nargs=-1, type=click.UNPROCESSED)
def execute_cmd(target: str, command: str, args: tuple[str, ...]) -> None:
    """Execute a plugin command on a remote server.

    TARGET is the server alias or project:server.
    COMMAND is in plugin:command format.
    ARGS are passed to the command.

    \\b
    Examples:
      swim exec web01 hello:greet
      swim exec web01 hello:greet --name=World
      swim exec web01@prod hello:echo --message="Hello"
    """
    config = load_config()

    # Resolve target, trying both user@alias and alias@project for 2-part targets
    result = resolve_ambiguous_target(config, target)
    if not result:
        error(f"Server not found: {target}")
        raise click.exceptions.Exit(1)

    _, server, _ = result

    # Parse plugin:command
    try:
        plugin_name, command_name = parse_plugin_command(command)
    except ValueError as e:
        error(str(e))
        raise click.exceptions.Exit(1) from None

    # Parse arguments
    cmd_args = parse_arguments(args)

    # Remove _positional for API call - they aren't supported
    if "_positional" in cmd_args:
        error("Positional arguments are not supported. Use --key=value format.")
        raise click.exceptions.Exit(1)

    # Resolve swims port for this server
    swims_port = resolve_swims_port(server, config)

    client = SwimsClient(host=server.address, port=swims_port, timeout=EXEC_HTTP_TIMEOUT)

    try:
        response = client.execute_command(plugin_name, command_name, cmd_args)
    except SwimsClientError as e:
        swims_error(f"Failed to execute {plugin_name}:{command_name} on {server.alias}", e)
        raise click.exceptions.Exit(1) from None

    # Display result
    if response.get("success"):
        success(response.get("message", "Command executed successfully"))
        if "data" in response and response["data"]:
            console.print("\n[dim]Data:[/dim]")
            console.print_json(json.dumps(response["data"]))
    else:
        error(response.get("message", "Command failed"))
        raise click.exceptions.Exit(1)
