"""Base classes and data models for the plugin system.

Defines the core data structures used by plugins, including:
- HealthStatus/HealthCheckResult for health checks
- CommandArgument/CommandResult for command execution
- PluginMeta/Plugin for plugin metadata and lifecycle
- PluginCommand for command definitions
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path
from types import ModuleType
from typing import Any

from swim_server.plugins.manifest import PluginManifest


class HealthStatus(Enum):
    """Status of a health check."""

    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"
    DEGRADED = "degraded"
    TIMEOUT = "timeout"
    ERROR = "error"


class PluginStatus(Enum):
    """Status of a loaded plugin."""

    LOADED = "loaded"
    ERROR = "error"
    DISABLED = "disabled"


@dataclass
class HealthCheckResult:
    """Result of a health check from a plugin."""

    status: HealthStatus
    message: str
    metrics: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    duration_ms: float = 0
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_dict(self, verbose: bool = False) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization.

        Args:
            verbose: Include warnings and full metrics if True.

        Returns:
            Dictionary representation.
        """
        result: dict[str, Any] = {
            "status": self.status.value,
            "message": self.message,
        }

        if verbose:
            result["metrics"] = self.metrics
            result["warnings"] = self.warnings
            result["duration_ms"] = self.duration_ms
            result["timestamp"] = self.timestamp.isoformat()
        elif self.metrics:
            # Include metrics in non-verbose mode too, but not warnings
            result["metrics"] = self.metrics

        return result


@dataclass
class CommandArgument:
    """Schema for a command argument."""

    name: str
    type: str  # "string", "int", "float", "bool", "enum"
    required: bool = True
    default: Any = None
    description: str = ""
    choices: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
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

    def validate(self, value: Any) -> tuple[bool, str]:
        """Validate a value against this argument schema.

        Args:
            value: The value to validate.

        Returns:
            Tuple of (is_valid, error_message).
        """
        if value is None:
            if self.required:
                return False, f"Missing required argument: {self.name}"
            return True, ""

        # Enum type: check against choices list
        if self.type == "enum":
            if not isinstance(value, str):
                return False, f"Argument {self.name} must be a string (enum)"
            if self.choices and value not in self.choices:
                return False, f"Argument {self.name} must be one of: {', '.join(self.choices)}. Got: {value!r}"
            return True, ""

        type_map: dict[str, type | tuple[type, ...]] = {
            "string": str,
            "int": int,
            "float": (int, float),
            "bool": bool,
        }

        expected_type = type_map.get(self.type)
        if expected_type is None:
            return False, f"Unknown type: {self.type}"

        if not isinstance(value, expected_type):
            return False, f"Argument {self.name} must be {self.type}, got {type(value).__name__}"

        return True, ""


@dataclass
class CommandResult:
    """Result of executing a plugin command."""

    success: bool
    message: str
    data: dict[str, Any] = field(default_factory=dict)
    exit_code: int = 0
    duration_ms: float = 0

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "success": self.success,
            "message": self.message,
            "data": self.data,
            "exit_code": self.exit_code,
            "duration_ms": self.duration_ms,
        }


@dataclass
class PluginCommand:
    """A command exposed by a plugin."""

    name: str
    description: str
    arguments: list[CommandArgument] = field(default_factory=list)
    execute: Callable[..., CommandResult] | None = None
    timeout_override: float | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization (without execute)."""
        result: dict[str, Any] = {
            "name": self.name,
            "description": self.description,
            "arguments": [arg.to_dict() for arg in self.arguments],
        }
        if self.timeout_override is not None:
            result["timeout_override"] = self.timeout_override
        return result

    def validate_args(self, args: dict[str, Any]) -> tuple[bool, str]:
        """Validate arguments against this command's schema.

        Args:
            args: Dictionary of argument name -> value.

        Returns:
            Tuple of (is_valid, error_message).
        """
        for arg in self.arguments:
            value = args.get(arg.name, arg.default)
            is_valid, error = arg.validate(value)
            if not is_valid:
                return False, error
        return True, ""


@dataclass
class PluginMeta:
    """Metadata extracted from plugin module."""

    name: str
    version: str
    description: str
    author: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result: dict[str, Any] = {
            "name": self.name,
            "version": self.version,
            "description": self.description,
        }
        if self.author:
            result["author"] = self.author
        return result


@dataclass
class Plugin:
    """A loaded plugin instance."""

    meta: PluginMeta
    module: ModuleType
    file_path: Path
    health_check: Callable[[], HealthCheckResult] | None = None
    commands: dict[str, PluginCommand] = field(default_factory=dict)
    config_schema: dict[str, Any] | None = None
    configure_fn: Callable[[dict[str, Any]], None] | None = None
    set_logger_fn: Callable[..., None] | None = None  # Callable[[logging.Logger], None] | None
    manifest: PluginManifest | None = None
    loaded_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    status: PluginStatus = PluginStatus.LOADED
    error_message: str | None = None

    def to_dict(self, include_commands: bool = True) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization.

        Args:
            include_commands: Include command details if True.

        Returns:
            Dictionary representation.
        """
        result: dict[str, Any] = {
            "meta": self.meta.to_dict(),
            "status": self.status.value,
            "has_health_check": self.health_check is not None,
            "loaded_at": self.loaded_at.isoformat(),
        }

        if include_commands:
            result["commands"] = [cmd.to_dict() for cmd in self.commands.values()]
            result["command_count"] = len(self.commands)

        if self.error_message:
            result["error_message"] = self.error_message

        if self.config_schema:
            result["config_schema"] = self.config_schema

        return result

    def to_summary(self) -> dict[str, Any]:
        """Convert to summary dictionary for listing."""
        return {
            "name": self.meta.name,
            "version": self.meta.version,
            "description": self.meta.description,
            "has_health_check": self.health_check is not None,
            "command_count": len(self.commands),
        }
