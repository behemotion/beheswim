"""Configuration management for Swim.

Handles loading, saving, and managing the TOML configuration file.
Uses atomic writes to prevent corruption per research.md best practices.
"""

from __future__ import annotations

import os
import tempfile
import tomllib
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

# Default configuration values
DEFAULT_PROJECT = "hosts"
DEFAULT_PORT = 22
SERVICE_NAME = "swim"

# Default swims settings
DEFAULT_SWIMS_PORT = 8018
DEFAULT_PLUGIN_TIMEOUT = 5.0
DEFAULT_COMMAND_TIMEOUT = 30.0
DEFAULT_PLUGIN_DIR = "~/.config/swim/plugins"

# Client-side HTTP timeout for execute commands — must exceed the server's
# maximum command timeout (120s for inference:switch) with margin
EXEC_HTTP_TIMEOUT = 150.0


@dataclass
class Server:
    """A server configuration entry."""

    alias: str
    address: str
    user: str
    port: int = DEFAULT_PORT
    ssh_key: str | None = None
    swims_port: int | None = None  # Swims daemon port (None = use global default)


@dataclass
class Project:
    """A project containing servers."""

    name: str
    servers: dict[str, Server] = field(default_factory=dict)


def resolve_swims_port(server: Server, config: Config) -> int:
    """Resolve the swims port for a server.

    Priority: server.swims_port -> config.settings.swims.port -> DEFAULT_SWIMS_PORT
    """
    if server.swims_port is not None:
        return server.swims_port
    return config.settings.swims.port


@dataclass
class SwimsSettings:
    """Settings for swims server."""

    port: int = DEFAULT_SWIMS_PORT
    plugin_timeout: float = DEFAULT_PLUGIN_TIMEOUT
    command_timeout: float = DEFAULT_COMMAND_TIMEOUT
    plugin_dir: str = DEFAULT_PLUGIN_DIR
    token: str = ""
    max_requests_per_minute: int = 60  # 60 = 1 request per second default
    tls_cert: str | None = None  # Path to TLS certificate
    tls_key: str | None = None  # Path to TLS private key
    plugin_versions: dict[str, str] = field(
        default_factory=dict
    )  # Plugin name -> version

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "port": self.port,
            "plugin_timeout": self.plugin_timeout,
            "command_timeout": self.command_timeout,
            "plugin_dir": self.plugin_dir,
            "token": self.token,
            "max_requests_per_minute": self.max_requests_per_minute,
            "tls_cert": self.tls_cert,
            "tls_key": self.tls_key,
            "plugin_versions": self.plugin_versions,
        }


@dataclass
class GlobalSettings:
    """Global swim settings."""

    swims: SwimsSettings = field(default_factory=SwimsSettings)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "swims": self.swims.to_dict(),
        }


@dataclass
class CachedCommandArg:
    """A cached command argument schema."""

    name: str
    type: str
    required: bool = True
    default: Any = None
    description: str = ""
    choices: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        result: dict[str, Any] = {
            "name": self.name,
            "type": self.type,
            "required": self.required,
            "description": self.description,
        }
        if not self.required and self.default is not None:
            result["default"] = self.default
        if self.choices:
            result["choices"] = self.choices
        return result


@dataclass
class CachedCommand:
    """A command cached from a remote host."""

    plugin_name: str
    command_name: str
    description: str
    arguments: list[CachedCommandArg] = field(default_factory=list)
    last_updated: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        result: dict[str, Any] = {
            "plugin_name": self.plugin_name,
            "command_name": self.command_name,
            "description": self.description,
            "arguments": [arg.to_dict() for arg in self.arguments],
        }
        if self.last_updated:
            result["last_updated"] = self.last_updated.isoformat()
        return result


@dataclass
class HostCache:
    """Cached data for a specific host."""

    hostname: str
    commands: dict[str, CachedCommand] = field(default_factory=dict)
    plugins: list[str] = field(default_factory=list)
    last_updated: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        result: dict[str, Any] = {
            "hostname": self.hostname,
            "plugins": self.plugins,
            "commands": {k: v.to_dict() for k, v in self.commands.items()},
        }
        if self.last_updated:
            result["last_updated"] = self.last_updated.isoformat()
        return result


@dataclass
class Config:
    """Root configuration structure."""

    default_project: str = DEFAULT_PROJECT
    projects: dict[str, Project] = field(default_factory=dict)
    settings: GlobalSettings = field(default_factory=GlobalSettings)
    plugins: dict[str, dict[str, Any]] = field(default_factory=dict)
    hosts: dict[str, HostCache] = field(default_factory=dict)


def get_config_path() -> Path:
    """Get the configuration file path.

    Uses SWIM_CONFIG environment variable if set, otherwise uses
    the default path: ~/.config/swim/config.toml

    Returns:
        Path to the configuration file.
    """
    if config_path := os.environ.get("SWIM_CONFIG"):
        return Path(config_path)

    home = Path(os.environ.get("HOME", "~")).expanduser()
    return home / ".config" / "swim" / "config.toml"


def load_config() -> Config:
    """Load configuration from file.

    If the file doesn't exist, creates a default configuration
    with an empty 'hosts' project.

    Returns:
        The loaded or default configuration.
    """
    config_path = get_config_path()

    if not config_path.exists():
        # Return default config with hosts project
        return Config(
            default_project=DEFAULT_PROJECT,
            projects={DEFAULT_PROJECT: Project(name=DEFAULT_PROJECT)},
        )

    with open(config_path, "rb") as f:
        data = tomllib.load(f)

    return _parse_config(data)


def _parse_config(data: dict[str, Any]) -> Config:
    """Parse raw TOML data into Config structure.

    Args:
        data: Raw dictionary from TOML parsing.

    Returns:
        Parsed Config object.
    """
    settings_data = data.get("settings", {})
    default_project = settings_data.get("default_project", DEFAULT_PROJECT)

    # Parse swims settings
    swims_data = settings_data.get("swims", {})
    swims_settings = SwimsSettings(
        port=swims_data.get("port", DEFAULT_SWIMS_PORT),
        plugin_timeout=swims_data.get("plugin_timeout", DEFAULT_PLUGIN_TIMEOUT),
        command_timeout=swims_data.get("command_timeout", DEFAULT_COMMAND_TIMEOUT),
        plugin_dir=swims_data.get("plugin_dir", DEFAULT_PLUGIN_DIR),
        token=swims_data.get("token", ""),
        max_requests_per_minute=swims_data.get("max_requests_per_minute", 0),
        tls_cert=swims_data.get("tls_cert"),
        tls_key=swims_data.get("tls_key"),
        plugin_versions=swims_data.get("plugin_versions", {}),
    )
    global_settings = GlobalSettings(swims=swims_settings)

    # Parse projects
    projects: dict[str, Project] = {}
    projects_data = data.get("projects", {})

    for project_name, project_data in projects_data.items():
        servers: dict[str, Server] = {}
        servers_data = project_data.get("servers", {})

        for alias, server_data in servers_data.items():
            servers[alias] = Server(
                alias=alias,
                address=server_data.get("address", ""),
                user=server_data.get("user", ""),
                port=server_data.get("port", DEFAULT_PORT),
                ssh_key=server_data.get("ssh_key"),
                swims_port=server_data.get("swims_port"),
            )

        projects[project_name] = Project(name=project_name, servers=servers)

    # Ensure default project exists
    if default_project not in projects:
        projects[default_project] = Project(name=default_project)

    # Parse plugin settings
    plugins_data: dict[str, dict[str, Any]] = data.get("plugins", {})

    # Parse host cache
    hosts: dict[str, HostCache] = {}
    hosts_data = data.get("hosts", {})
    for hostname, host_data in hosts_data.items():
        commands: dict[str, CachedCommand] = {}
        commands_data = host_data.get("commands", {})
        for plugin_name, plugin_commands in commands_data.items():
            for cmd_name, cmd_data in plugin_commands.items():
                key = f"{plugin_name}:{cmd_name}"
                args = [
                    CachedCommandArg(
                        name=arg.get("name", ""),
                        type=arg.get("type", "string"),
                        required=arg.get("required", True),
                        default=arg.get("default"),
                        description=arg.get("description", ""),
                        choices=arg.get("choices", []),
                    )
                    for arg in cmd_data.get("arguments", [])
                ]
                commands[key] = CachedCommand(
                    plugin_name=plugin_name,
                    command_name=cmd_name,
                    description=cmd_data.get("description", ""),
                    arguments=args,
                )

        hosts[hostname] = HostCache(
            hostname=hostname,
            commands=commands,
            plugins=host_data.get("plugins", []),
        )

    return Config(
        default_project=default_project,
        projects=projects,
        settings=global_settings,
        plugins=plugins_data,
        hosts=hosts,
    )


def save_config(config: Config) -> None:
    """Save configuration to file atomically.

    Uses temp file + rename pattern to prevent corruption.
    Creates parent directories if they don't exist.

    Args:
        config: The configuration to save.
    """
    config_path = get_config_path()

    # Create parent directories with secure permissions
    config_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)

    # Build TOML content
    content = _serialize_config(config)

    # Atomic write: write to temp file, then rename
    fd, temp_path = tempfile.mkstemp(
        dir=config_path.parent,
        prefix=".config_",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "w") as f:
            f.write(content)
        os.replace(temp_path, config_path)
    except Exception:
        # Clean up temp file on failure
        if os.path.exists(temp_path):
            os.unlink(temp_path)
        raise


def _serialize_config(config: Config) -> str:
    """Serialize Config to TOML string.

    Args:
        config: The configuration to serialize.

    Returns:
        TOML-formatted string.
    """
    lines = []

    # Settings section
    lines.append("[settings]")
    lines.append(f'default_project = "{config.default_project}"')
    lines.append("")

    # Swims settings
    lines.append("[settings.swims]")
    lines.append(f"port = {config.settings.swims.port}")
    lines.append(f"plugin_timeout = {config.settings.swims.plugin_timeout}")
    lines.append(f"command_timeout = {config.settings.swims.command_timeout}")
    lines.append(f'plugin_dir = "{config.settings.swims.plugin_dir}"')
    lines.append("")

    # Projects section
    lines.append("[projects]")
    lines.append("")

    for project_name, project in sorted(config.projects.items()):
        lines.append(f"[projects.{project_name}]")
        lines.append("")
        lines.append(f"[projects.{project_name}.servers]")
        lines.append("")

        for alias, server in sorted(project.servers.items()):
            lines.append(f"[projects.{project_name}.servers.{alias}]")
            lines.append(f'address = "{server.address}"')
            lines.append(f"port = {server.port}")
            lines.append(f'user = "{server.user}"')
            if server.ssh_key:
                lines.append(f'ssh_key = "{server.ssh_key}"')
            if server.swims_port is not None:
                lines.append(f"swims_port = {server.swims_port}")
            lines.append("")

    # Plugin settings
    for plugin_name, plugin_config in sorted(config.plugins.items()):
        lines.append(f"[plugins.{plugin_name}]")
        for key, value in sorted(plugin_config.items()):
            if isinstance(value, str):
                lines.append(f'{key} = "{value}"')
            else:
                lines.append(f"{key} = {value}")
        lines.append("")

    # Host cache
    for hostname, host_cache in sorted(config.hosts.items()):
        # Quote hostname if it contains dots (e.g., IP addresses)
        host_key = f'"{hostname}"' if "." in hostname else hostname
        lines.append(f"[hosts.{host_key}]")
        if host_cache.last_updated:
            lines.append(f'last_updated = "{host_cache.last_updated.isoformat()}"')
        if host_cache.plugins:
            plugins_str = ", ".join(f'"{p}"' for p in host_cache.plugins)
            lines.append(f"plugins = [{plugins_str}]")
        lines.append("")

        # Group commands by plugin
        commands_by_plugin: dict[str, list[CachedCommand]] = {}
        for cmd in host_cache.commands.values():
            if cmd.plugin_name not in commands_by_plugin:
                commands_by_plugin[cmd.plugin_name] = []
            commands_by_plugin[cmd.plugin_name].append(cmd)

        for plugin_name, cmds in sorted(commands_by_plugin.items()):
            for cmd in cmds:
                lines.append(
                    f"[hosts.{host_key}.commands.{plugin_name}.{cmd.command_name}]"
                )
                lines.append(f'description = "{cmd.description}"')
                if cmd.arguments:
                    args_strs = []
                    for arg in cmd.arguments:
                        arg_parts = [f'name = "{arg.name}"', f'type = "{arg.type}"']
                        arg_parts.append(f"required = {str(arg.required).lower()}")
                        if arg.description:
                            arg_parts.append(f'description = "{arg.description}"')
                        args_strs.append("{ " + ", ".join(arg_parts) + " }")
                    lines.append(f"arguments = [{', '.join(args_strs)}]")
                else:
                    lines.append("arguments = []")
                lines.append("")

    return "\n".join(lines)
