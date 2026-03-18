"""Request and response schemas for swims API.

Provides validation and serialization for API data structures.
These schemas mirror the OpenAPI definitions in contracts/swims-api.yaml.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SystemMetrics:
    """System metrics included in verbose health responses."""

    hostname: str
    uptime: int
    cpu: float
    memory: float
    load: list[float] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "hostname": self.hostname,
            "uptime": self.uptime,
            "cpu": self.cpu,
            "memory": self.memory,
            "load": self.load,
        }


@dataclass
class PluginHealth:
    """Plugin health info in health responses."""

    name: str
    status: str
    version: str | None = None
    message: str | None = None
    duration_ms: float | None = None
    metrics: dict[str, Any] | None = None
    warnings: list[str] | None = None

    def to_dict(self, verbose: bool = False) -> dict[str, Any]:
        """Convert to dictionary.

        Args:
            verbose: Include all fields if True.
        """
        result: dict[str, Any] = {
            "name": self.name,
            "status": self.status,
        }

        if verbose:
            if self.version:
                result["version"] = self.version
            if self.message:
                result["message"] = self.message
            if self.duration_ms is not None:
                result["duration_ms"] = self.duration_ms
            if self.metrics:
                result["metrics"] = self.metrics
            if self.warnings:
                result["warnings"] = self.warnings
        else:
            if self.message:
                result["message"] = self.message
            if self.metrics:
                result["metrics"] = self.metrics

        return result


@dataclass
class HealthResponse:
    """Response from /health endpoint."""

    status: str
    message: str
    timestamp: str
    system: SystemMetrics | None = None
    plugins: list[PluginHealth] | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        result: dict[str, Any] = {
            "status": self.status,
            "message": self.message,
            "timestamp": self.timestamp,
        }

        if self.system:
            result["system"] = self.system.to_dict()

        if self.plugins:
            result["plugins"] = [p.to_dict() for p in self.plugins]

        return result


@dataclass
class ExecuteRequest:
    """Request body for /execute endpoint."""

    plugin: str
    command: str
    args: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ExecuteRequest:
        """Create from dictionary.

        Args:
            data: Request data.

        Returns:
            ExecuteRequest instance.

        Raises:
            ValueError: If required fields are missing.
        """
        plugin = data.get("plugin")
        command = data.get("command")

        if not plugin:
            raise ValueError("Missing required field: plugin")
        if not command:
            raise ValueError("Missing required field: command")

        return cls(
            plugin=plugin,
            command=command,
            args=data.get("args", {}),
        )


@dataclass
class ReloadResponse:
    """Response from /reload endpoint."""

    success: bool
    loaded_count: int
    failed_count: int = 0
    errors: list[dict[str, str]] | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        result: dict[str, Any] = {
            "success": self.success,
            "loaded_count": self.loaded_count,
            "failed_count": self.failed_count,
        }

        if self.errors:
            result["errors"] = self.errors

        return result


@dataclass
class ErrorResponse:
    """Error response schema."""

    error: str
    message: str
    details: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        result: dict[str, Any] = {
            "error": self.error,
            "message": self.message,
        }

        if self.details:
            result["details"] = self.details

        return result
