"""Configuration management for Swim.

Handles loading, saving, and managing the TOML configuration file.
Uses atomic writes to prevent corruption per research.md best practices.
"""

from __future__ import annotations

import os
import tempfile
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Default configuration values
DEFAULT_PROJECT = "hosts"
DEFAULT_PORT = 22
SERVICE_NAME = "swim"


@dataclass
class Server:
    """A server configuration entry."""

    alias: str
    address: str
    user: str
    port: int = DEFAULT_PORT
    ssh_key: str | None = None


@dataclass
class Project:
    """A project containing servers."""

    name: str
    servers: dict[str, Server] = field(default_factory=dict)


@dataclass
class Config:
    """Root configuration structure."""

    default_project: str = DEFAULT_PROJECT
    projects: dict[str, Project] = field(default_factory=dict)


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
    settings = data.get("settings", {})
    default_project = settings.get("default_project", DEFAULT_PROJECT)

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
            )

        projects[project_name] = Project(name=project_name, servers=servers)

    # Ensure default project exists
    if default_project not in projects:
        projects[default_project] = Project(name=default_project)

    return Config(default_project=default_project, projects=projects)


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
            lines.append("")

    return "\n".join(lines)
