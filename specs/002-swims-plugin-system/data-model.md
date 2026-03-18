# Data Model: Swims Plugin System & Global Configuration

**Feature Branch**: `002-swims-plugin-system`
**Date**: 2025-11-30

## Entities

### Plugin

A loadable Python module that provides health checks and/or action commands.

```python
@dataclass
class PluginMeta:
    """Metadata extracted from plugin module."""
    name: str                    # Unique plugin identifier (e.g., "llama")
    version: str                 # Semantic version (e.g., "1.0.0")
    description: str             # Human-readable description
    author: str | None = None    # Optional author info

@dataclass
class Plugin:
    """A loaded plugin instance."""
    meta: PluginMeta
    module: ModuleType           # The loaded Python module
    file_path: Path              # Path to plugin file
    health_check: Callable[[], HealthCheckResult] | None  # Optional health check
    commands: dict[str, PluginCommand]  # Command name -> PluginCommand
    config_schema: dict | None   # Optional JSON schema for plugin config
    loaded_at: datetime          # When plugin was loaded
    status: PluginStatus         # loaded, error, disabled
    error_message: str | None    # Error details if status == error
```

**Validation Rules**:
- `name`: Required, alphanumeric + underscores, unique across loaded plugins
- `version`: Required, must be valid semver format
- `description`: Required, non-empty string
- Plugin file must be `.py` file with valid Python syntax
- Must have `PLUGIN_META` dict or raise validation error

**State Transitions**:
```
[discovered] → [loading] → [loaded] → [disabled]
                   ↓            ↓
               [error]     [reloading] → [loaded]
```

---

### PluginCommand

An action that can be executed remotely via a plugin.

```python
@dataclass
class CommandArgument:
    """Schema for a command argument."""
    name: str                    # Argument name
    type: str                    # "string", "int", "float", "bool"
    required: bool = True        # Whether argument is required
    default: Any = None          # Default value if not required
    description: str = ""        # Help text

@dataclass
class PluginCommand:
    """A command exposed by a plugin."""
    name: str                    # Command name (e.g., "load-model")
    description: str             # Human-readable description
    arguments: list[CommandArgument]  # Argument definitions
    execute: Callable[..., CommandResult]  # Execution function
    timeout_override: float | None = None  # Custom timeout (default: 30s)
```

**Validation Rules**:
- `name`: Required, alphanumeric + hyphens, unique within plugin
- `execute`: Must be callable, signature matches arguments
- Arguments validated against schema before execution

---

### PluginRegistry

Manages plugin discovery, loading, and lifecycle.

```python
@dataclass
class PluginRegistry:
    """Central registry for all plugins."""
    plugins: dict[str, Plugin]   # plugin_name -> Plugin
    plugin_dir: Path             # Directory to scan for plugins
    load_errors: list[tuple[Path, str]]  # (file, error_message)
    last_reload: datetime | None # When registry was last reloaded
```

**Operations**:
- `discover()`: Scan plugin_dir for `.py` files
- `load(path)`: Load single plugin, validate, register
- `unload(name)`: Remove plugin from registry
- `reload_all()`: Unload all, rediscover, reload
- `get(name)`: Get plugin by name
- `list()`: List all loaded plugins

---

### HealthCheckResult

Response from a plugin's health check.

```python
from enum import Enum

class HealthStatus(Enum):
    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"
    DEGRADED = "degraded"
    TIMEOUT = "timeout"
    ERROR = "error"

@dataclass
class HealthCheckResult:
    """Result of a health check from a plugin."""
    status: HealthStatus
    message: str                 # Human-readable status message
    metrics: dict[str, Any] = field(default_factory=dict)  # Key-value metrics
    warnings: list[str] = field(default_factory=list)      # Warning messages
    duration_ms: float = 0       # How long check took
    timestamp: datetime = field(default_factory=datetime.utcnow)
```

**Verbose Mode Extensions**:
When verbose=True, response includes additional fields:
- `plugin_name`, `plugin_version`
- Full `warnings` list (hidden in non-verbose)
- `duration_ms` per plugin

---

### CommandResult

Response from executing a plugin command.

```python
@dataclass
class CommandResult:
    """Result of executing a plugin command."""
    success: bool                # Whether command succeeded
    message: str                 # Human-readable result message
    data: dict[str, Any] = field(default_factory=dict)  # Command output
    exit_code: int = 0           # 0 for success, non-zero for errors
    duration_ms: float = 0       # How long command took
```

---

### GlobalConfig (Extended)

Extension to existing config structure for global settings.

```python
@dataclass
class SwimsSettings:
    """Settings for swims server."""
    port: int = 8018             # HTTP server port
    plugin_timeout: float = 5.0  # Health check timeout in seconds
    command_timeout: float = 30.0  # Command execution timeout
    plugin_dir: str = "~/.config/swim/plugins"

@dataclass
class GlobalSettings:
    """Global swim settings."""
    swims: SwimsSettings = field(default_factory=SwimsSettings)

# Extended Config (from swim/core/config.py)
@dataclass
class Config:
    """Root configuration structure."""
    default_project: str = "hosts"
    projects: dict[str, Project] = field(default_factory=dict)
    settings: GlobalSettings = field(default_factory=GlobalSettings)
    plugins: dict[str, dict] = field(default_factory=dict)  # Plugin-specific settings
    hosts: dict[str, HostCache] = field(default_factory=dict)  # Cached host data
```

---

### CachedCommand

Commands discovered from remote hosts, cached locally.

```python
@dataclass
class CachedCommand:
    """A command cached from a remote host."""
    plugin_name: str             # Plugin that provides this command
    command_name: str            # Command name
    description: str             # From remote discovery
    arguments: list[CommandArgument]  # Argument schema
    last_updated: datetime       # When cache was refreshed

@dataclass
class HostCache:
    """Cached data for a specific host."""
    hostname: str
    commands: dict[str, CachedCommand]  # "plugin:command" -> CachedCommand
    plugins: list[str]           # List of plugin names on host
    last_updated: datetime
```

---

## TOML Schema

### Config File Structure (`~/.config/swim/config.toml`)

```toml
[settings]
default_project = "hosts"

[settings.swims]
port = 8018
plugin_timeout = 5
command_timeout = 30
plugin_dir = "~/.config/swim/plugins"

[projects]
# Existing project structure...

[projects.hosts]
[projects.hosts.servers]
[projects.hosts.servers.myserver]
address = "192.168.1.100"
port = 22
user = "admin"

# Plugin-specific settings
[plugins.llama]
model_path = "/models"
default_model = "mistral-7b"

[plugins.docker]
socket_path = "/var/run/docker.sock"

# Cached host commands
[hosts.myserver]
last_updated = "2025-11-30T12:00:00Z"
plugins = ["llama", "system"]

[hosts.myserver.commands.llama.load-model]
description = "Load a model into memory"
arguments = [
    { name = "model", type = "string", required = true, description = "Model name" }
]

[hosts.myserver.commands.llama.status]
description = "Get current model status"
arguments = []
```

---

## Relationships

```
Config
├── settings: GlobalSettings
│   └── swims: SwimsSettings
├── projects: dict[str, Project]
│   └── servers: dict[str, Server]
├── plugins: dict[str, dict]      # Plugin configs
└── hosts: dict[str, HostCache]   # Cached remote data
    └── commands: dict[str, CachedCommand]

PluginRegistry
└── plugins: dict[str, Plugin]
    ├── meta: PluginMeta
    ├── commands: dict[str, PluginCommand]
    │   └── arguments: list[CommandArgument]
    └── health_check: Callable → HealthCheckResult

PluginCommand.execute() → CommandResult
Plugin.health_check() → HealthCheckResult
```

---

## Index Recommendations

For efficient lookup:
- `PluginRegistry.plugins` keyed by `plugin_name` for O(1) plugin lookup
- `Plugin.commands` keyed by `command_name` for O(1) command lookup
- `HostCache.commands` keyed by `"plugin:command"` for client-side lookup
