"""Plugin system for swim_server.

Provides plugin discovery, loading, and management for health checks
and remote commands.
"""

from swim_server.plugins.base import (
    CommandArgument,
    CommandResult,
    HealthCheckResult,
    HealthStatus,
    Plugin,
    PluginCommand,
    PluginMeta,
    PluginStatus,
)
from swim_server.plugins.registry import PluginRegistry

__all__ = [
    "CommandArgument",
    "CommandResult",
    "HealthCheckResult",
    "HealthStatus",
    "Plugin",
    "PluginCommand",
    "PluginMeta",
    "PluginRegistry",
    "PluginStatus",
]
