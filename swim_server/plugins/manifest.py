"""Plugin manifest loader (plugin.toml sidecar files)."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class PluginManifest:
    """Parsed content of a plugin.toml sidecar file."""

    name: str
    version: str
    description: str
    author: str = ""
    min_swims: str = ""
    config_defaults: dict[str, Any] = field(default_factory=dict)


def load_manifest(plugin_path: Path) -> PluginManifest | None:
    """Load plugin.toml sidecar for a plugin .py file.

    Args:
        plugin_path: Path to the plugin .py file.

    Returns:
        PluginManifest if sidecar exists, None otherwise.
    """
    toml_path = plugin_path.with_suffix(".toml")
    if not toml_path.exists():
        return None

    with open(toml_path, "rb") as f:
        data = tomllib.load(f)

    plugin_data = data.get("plugin", {})
    return PluginManifest(
        name=plugin_data.get("name", ""),
        version=plugin_data.get("version", ""),
        description=plugin_data.get("description", ""),
        author=plugin_data.get("author", ""),
        min_swims=plugin_data.get("min_swims", ""),
        config_defaults=plugin_data.get("config_defaults", {}),
    )
