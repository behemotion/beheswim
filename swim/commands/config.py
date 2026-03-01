"""Config command for Swim CLI.

Implements `swim config` to manage global settings:
- swim config list          - List all settings
- swim config get <key>     - Get a setting value
- swim config set <key> <value> - Set a setting value
- swim config reset <key>   - Reset a setting to default
"""

from __future__ import annotations

from typing import Any

import click
from rich.table import Table

from swim.core.config import (
    DEFAULT_COMMAND_TIMEOUT,
    DEFAULT_PLUGIN_DIR,
    DEFAULT_PLUGIN_TIMEOUT,
    DEFAULT_SWIMS_PORT,
    Config,
    load_config,
    save_config,
)
from swim.ui import console, error, success, warning

# Valid settings and their types
SETTINGS_SCHEMA: dict[str, dict[str, Any]] = {
    "swims.port": {
        "type": int,
        "default": DEFAULT_SWIMS_PORT,
        "description": "HTTP port for swims server",
        "validate": lambda v: 1 <= v <= 65535,
        "validate_error": "Port must be between 1 and 65535",
    },
    "swims.plugin_timeout": {
        "type": float,
        "default": DEFAULT_PLUGIN_TIMEOUT,
        "description": "Plugin health check timeout in seconds",
        "validate": lambda v: v > 0,
        "validate_error": "Timeout must be positive",
    },
    "swims.command_timeout": {
        "type": float,
        "default": DEFAULT_COMMAND_TIMEOUT,
        "description": "Command execution timeout in seconds",
        "validate": lambda v: v > 0,
        "validate_error": "Timeout must be positive",
    },
    "swims.plugin_dir": {
        "type": str,
        "default": DEFAULT_PLUGIN_DIR,
        "description": "Directory containing plugins",
    },
}

SERVER_PROPERTIES_SCHEMA: dict[str, dict[str, Any]] = {
    "swims_port": {
        "type": int,
        "validate": lambda v: 1 <= v <= 65535,
        "validate_error": "Port must be between 1 and 65535",
    },
    "port": {
        "type": int,
        "validate": lambda v: 1 <= v <= 65535,
        "validate_error": "Port must be between 1 and 65535",
    },
}


def get_setting_value(config: Config, key: str) -> Any:
    """Get a setting value from config.

    Args:
        config: The configuration.
        key: The setting key (e.g., "swims.port" or "servers.web-01.swims_port").

    Returns:
        The setting value.

    Raises:
        KeyError: If key is not a valid setting.
    """
    parts = key.split(".", 1)
    if len(parts) != 2:
        raise KeyError(f"Invalid key format: {key}")

    section, rest = parts

    if section == "swims":
        swims = config.settings.swims
        if rest == "port":
            return swims.port
        elif rest == "plugin_timeout":
            return swims.plugin_timeout
        elif rest == "command_timeout":
            return swims.command_timeout
        elif rest == "plugin_dir":
            return swims.plugin_dir
        else:
            raise KeyError(f"Unknown setting: {key}")
    elif section == "servers":
        # Parse servers.<alias>.<property>
        server_parts = rest.split(".", 1)
        if len(server_parts) != 2:
            raise KeyError(f"Invalid server key format: {key}")

        alias, property_name = server_parts

        # Find server in any project
        server = None
        for project in config.projects.values():
            if alias in project.servers:
                server = project.servers[alias]
                break

        if server is None:
            raise KeyError(f"Server not found: {alias}")

        # Validate property exists
        if property_name not in SERVER_PROPERTIES_SCHEMA:
            raise KeyError(f"Unknown server property: {property_name}")

        # Return property value
        if property_name == "swims_port":
            value = server.swims_port
            # Show default if None
            if value is None:
                from swim.core.config import resolve_swims_port
                default_port = resolve_swims_port(server, config)
                return f"(default: {default_port})"
            return value
        elif property_name == "port":
            return server.port
        else:
            raise KeyError(f"Unknown server property: {property_name}")
    else:
        raise KeyError(f"Unknown section: {section}")


def set_setting_value(config: Config, key: str, value: Any) -> None:
    """Set a setting value in config.

    Args:
        config: The configuration to modify.
        key: The setting key.
        value: The value to set.

    Raises:
        KeyError: If key is not a valid setting.
        ValueError: If value is invalid.
    """
    parts = key.split(".", 1)
    if len(parts) != 2:
        raise KeyError(f"Invalid key format: {key}")

    section, rest = parts

    if section == "swims":
        # Validate against schema
        schema = SETTINGS_SCHEMA.get(key)
        if schema is None:
            raise KeyError(f"Unknown setting: {key}")

        # Type conversion
        try:
            typed_value = schema["type"](value)
        except (ValueError, TypeError) as e:
            raise ValueError(f"Invalid value for {key}: {e}") from e

        # Custom validation
        if "validate" in schema and not schema["validate"](typed_value):
            raise ValueError(schema.get("validate_error", f"Invalid value for {key}"))

        # Warn about privileged ports
        if key == "swims.port" and typed_value < 1024:
            warning(f"Port {typed_value} requires root privileges")

        # Set the value
        if rest == "port":
            config.settings.swims.port = typed_value
        elif rest == "plugin_timeout":
            config.settings.swims.plugin_timeout = typed_value
        elif rest == "command_timeout":
            config.settings.swims.command_timeout = typed_value
        elif rest == "plugin_dir":
            config.settings.swims.plugin_dir = typed_value
    elif section == "servers":
        # Parse servers.<alias>.<property>
        server_parts = rest.split(".", 1)
        if len(server_parts) != 2:
            raise KeyError(f"Invalid server key format: {key}")

        alias, property_name = server_parts

        # Find server in any project
        server = None
        for project in config.projects.values():
            if alias in project.servers:
                server = project.servers[alias]
                break

        if server is None:
            raise KeyError(f"Server not found: {alias}")

        # Validate property exists
        if property_name not in SERVER_PROPERTIES_SCHEMA:
            raise KeyError(f"Unknown server property: {property_name}")

        schema = SERVER_PROPERTIES_SCHEMA[property_name]

        # Type conversion
        try:
            typed_value = schema["type"](value)
        except (ValueError, TypeError) as e:
            raise ValueError(f"Invalid value for {key}: {e}") from e

        # Custom validation
        if "validate" in schema and not schema["validate"](typed_value):
            raise ValueError(schema.get("validate_error", f"Invalid value for {key}"))

        # Warn about privileged ports
        if property_name in ("port", "swims_port") and typed_value < 1024:
            warning(f"Port {typed_value} requires root privileges")

        # Set the value
        if property_name == "swims_port":
            server.swims_port = typed_value
        elif property_name == "port":
            server.port = typed_value
    else:
        raise KeyError(f"Unknown section: {section}")


@click.group("config")
def config_cmd() -> None:
    """Manage swim configuration settings.

    \b
    Examples:
      swim config list                    List all settings
      swim config get swims.port          Get port setting
      swim config set swims.port 9090     Set port to 9090
      swim config reset swims.port        Reset port to default
    """
    pass


@config_cmd.command("list")
def config_list() -> None:
    """List all configuration settings."""
    config = load_config()

    table = Table(title="Configuration Settings")
    table.add_column("Setting", style="cyan")
    table.add_column("Value", style="green")
    table.add_column("Default")
    table.add_column("Description")

    for key, schema in sorted(SETTINGS_SCHEMA.items()):
        try:
            value = get_setting_value(config, key)
        except KeyError:
            value = "<error>"

        default = schema.get("default", "")
        description = schema.get("description", "")

        # Highlight if not default
        value_str = str(value)
        if value != default:
            value_str = f"[bold]{value_str}[/bold]"

        table.add_row(key, value_str, str(default), description)

    console.print()
    console.print(table)
    console.print()


@config_cmd.command("get")
@click.argument("key")
def config_get(key: str) -> None:
    """Get a configuration setting value.

    \b
    Arguments:
      KEY  Setting key (e.g., swims.port)
    """
    config = load_config()

    try:
        value = get_setting_value(config, key)
        console.print(value)
    except KeyError as e:
        error(str(e))
        raise click.exceptions.Exit(1) from None


@config_cmd.command("set")
@click.argument("key")
@click.argument("value")
def config_set(key: str, value: str) -> None:
    """Set a configuration setting value.

    \b
    Arguments:
      KEY    Setting key (e.g., swims.port)
      VALUE  Value to set
    """
    config = load_config()

    try:
        set_setting_value(config, key, value)
        save_config(config)
        success(f"Set {key} = {value}")
    except (KeyError, ValueError) as e:
        error(str(e))
        raise click.exceptions.Exit(1) from None


@config_cmd.command("reset")
@click.argument("key")
def config_reset(key: str) -> None:
    """Reset a configuration setting to its default value.

    \b
    Arguments:
      KEY  Setting key (e.g., swims.port)
    """
    config = load_config()

    schema = SETTINGS_SCHEMA.get(key)
    if schema is None:
        error(f"Unknown setting: {key}")
        raise click.exceptions.Exit(1)

    default = schema.get("default")
    if default is None:
        error(f"No default value for: {key}")
        raise click.exceptions.Exit(1)

    try:
        set_setting_value(config, key, default)
        save_config(config)
        success(f"Reset {key} to default: {default}")
    except (KeyError, ValueError) as e:
        error(str(e))
        raise click.exceptions.Exit(1) from None
