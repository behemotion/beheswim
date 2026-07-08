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
    dependencies: list[str] = field(default_factory=list)


class ManifestValidationError(Exception):
    """Raised when manifest validation fails."""

    pass


def load_manifest(plugin_path: Path, require: bool = False) -> PluginManifest:
    """Load plugin.toml sidecar for a plugin .py file.

    Args:
        plugin_path: Path to the plugin .py file.
        require: If True, raise error when manifest is missing.

    Returns:
        PluginManifest from sidecar file.

    Raises:
        ManifestValidationError: If manifest is missing and require=True,
                                or if required fields are missing.
    """
    toml_path = plugin_path.with_suffix(".toml")
    if not toml_path.exists():
        if require:
            raise ManifestValidationError(
                f"Plugin manifest required but not found at {toml_path}"
            )
        return PluginManifest(
            name="",
            version="",
            description="",
        )

    with open(toml_path, "rb") as f:
        data = tomllib.load(f)

    plugin_data = data.get("plugin", {})

    # Validate required fields
    name = plugin_data.get("name", "")
    version = plugin_data.get("version", "")
    description = plugin_data.get("description", "")

    if not name:
        raise ManifestValidationError("Plugin manifest missing required field: name")
    if not version:
        raise ManifestValidationError("Plugin manifest missing required field: version")
    if not description:
        raise ManifestValidationError(
            "Plugin manifest missing required field: description"
        )

    return PluginManifest(
        name=name,
        version=version,
        description=description,
        author=plugin_data.get("author", ""),
        min_swims=plugin_data.get("min_swims", ""),
        config_defaults=plugin_data.get("config_defaults", {}),
        dependencies=plugin_data.get("dependencies", []),
    )
