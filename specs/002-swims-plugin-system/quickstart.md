# Quickstart: Swims Plugin System

**Feature Branch**: `002-swims-plugin-system`
**Date**: 2025-11-30

## Overview

This guide covers:
1. Writing your first plugin
2. Installing and loading plugins
3. Using plugin commands from the client
4. Configuring swim global settings

---

## Part 1: Writing a Plugin

### Minimal Plugin Example

Create a file `hello_plugin.py`:

```python
"""Hello World plugin for swims.

Demonstrates the basic plugin structure with health check and commands.
"""

from dataclasses import dataclass
from datetime import datetime

# Required: Plugin metadata
PLUGIN_META = {
    "name": "hello",
    "version": "1.0.0",
    "description": "Hello World example plugin",
    "author": "Your Name",
}

# Optional: Health check function
def health_check():
    """Return health status for this plugin."""
    return {
        "status": "healthy",
        "message": "Hello plugin is operational",
        "metrics": {
            "greeting_count": 42,
            "last_greeting": datetime.now().isoformat(),
        },
    }

# Optional: Commands dictionary
COMMANDS = {
    "greet": {
        "description": "Greet someone by name",
        "arguments": [
            {"name": "name", "type": "string", "required": True, "description": "Name to greet"},
            {"name": "loud", "type": "bool", "required": False, "default": False, "description": "Shout the greeting"},
        ],
        "execute": lambda name, loud=False: {
            "success": True,
            "message": f"HELLO {name.upper()}!" if loud else f"Hello, {name}!",
        },
    },
    "goodbye": {
        "description": "Say goodbye",
        "arguments": [],
        "execute": lambda: {
            "success": True,
            "message": "Goodbye! 👋",
        },
    },
}
```

### Plugin Structure

Every plugin is a Python module that can contain:

| Item | Required | Description |
|------|----------|-------------|
| `PLUGIN_META` | Yes | Dict with `name`, `version`, `description` |
| `health_check()` | No | Function returning health status dict |
| `COMMANDS` | No | Dict mapping command names to command definitions |

### Health Check Return Format

```python
def health_check():
    return {
        "status": "healthy",  # or "unhealthy", "degraded"
        "message": "Human-readable status",
        "metrics": {          # Optional key-value metrics
            "key": "value",
        },
        "warnings": [         # Optional warning messages
            "Disk space low",
        ],
    }
```

### Command Definition Format

```python
COMMANDS = {
    "command-name": {
        "description": "What this command does",
        "arguments": [
            {
                "name": "arg_name",
                "type": "string",  # or "int", "float", "bool"
                "required": True,  # or False
                "default": None,   # Default value if not required
                "description": "Argument help text",
            },
        ],
        "execute": my_function,  # Callable with matching signature
        "timeout_override": 60,  # Optional: custom timeout in seconds
    },
}

def my_function(arg_name):
    return {
        "success": True,
        "message": "Command completed",
        "data": {"result": "value"},  # Optional additional data
    }
```

---

## Part 2: Installing Plugins

### On the Server (where swims runs)

1. Create the plugins directory:
```bash
mkdir -p ~/.config/swim/plugins
```

2. Copy your plugin file:
```bash
cp hello_plugin.py ~/.config/swim/plugins/
```

3. Restart swims (or trigger hot-reload):
```bash
# Restart
swims stop && swims start

# Or hot-reload (no restart needed)
kill -HUP $(cat /tmp/swims.pid)
```

4. Verify plugin loaded:
```bash
curl http://localhost:8080/plugins
```

### Plugin Directory Structure

```
~/.config/swim/
├── config.toml          # Configuration file
└── plugins/             # Plugin directory
    ├── hello_plugin.py  # Your plugins
    ├── llama_plugin.py
    └── docker_plugin.py
```

---

## Part 3: Using Plugin Commands

### From the Client (swim)

1. Update your command cache:
```bash
swim update myserver
```

2. See available commands:
```bash
swim update myserver  # Shows commands as they're cached
```

3. Execute commands:
```bash
# Simple command
swim myserver hello:goodbye

# Command with arguments
swim myserver hello:greet Alice

# Command with flags
swim myserver hello:greet Alice --loud
```

### Remote Command Execution Flow

```
┌─────────┐         ┌─────────────┐         ┌────────┐
│  swim   │ ──SSH──▶│   swims     │ ──────▶ │ Plugin │
│ client  │◀────────│   server    │◀──────  │        │
└─────────┘         └─────────────┘         └────────┘
     │                    │                      │
     │ swim host          │ HTTP API             │ execute()
     │ plugin:cmd         │ /execute             │
     │                    │                      │
```

---

## Part 4: Global Configuration

### Configure swims Port

```bash
# Set custom port
swim config set swims.port 9090

# View current setting
swim config get swims.port

# List all settings
swim config list
```

### Available Settings

| Setting | Default | Description |
|---------|---------|-------------|
| `swims.port` | 8080 | HTTP API port |
| `swims.plugin_timeout` | 5 | Health check timeout (seconds) |
| `swims.command_timeout` | 30 | Command execution timeout |
| `swims.plugin_dir` | `~/.config/swim/plugins` | Plugin directory |

### Plugin-Specific Settings

Plugins can have their own configuration in `config.toml`:

```toml
[plugins.llama]
model_path = "/path/to/models"
default_model = "mistral-7b"
max_memory_gb = 8
```

Access in plugin:
```python
# Plugins receive their config section
def health_check(config=None):
    model_path = config.get("model_path", "/default/path")
    # ...
```

---

## Part 5: Built-in Plugin Types

For common use cases, extend the built-in base classes:

### HTTP Health Check

```python
from swim_server.plugins.builtin import HTTPHealthCheck

class MyAPICheck(HTTPHealthCheck):
    PLUGIN_META = {
        "name": "myapi",
        "version": "1.0.0",
        "description": "Check MyAPI health",
    }

    url = "http://localhost:3000/health"
    expected_status = 200
    timeout = 5
```

### TCP Port Check

```python
from swim_server.plugins.builtin import TCPHealthCheck

class RedisCheck(TCPHealthCheck):
    PLUGIN_META = {
        "name": "redis",
        "version": "1.0.0",
        "description": "Check Redis connectivity",
    }

    host = "localhost"
    port = 6379
    timeout = 2
```

### Process Check

```python
from swim_server.plugins.builtin import ProcessHealthCheck

class NginxCheck(ProcessHealthCheck):
    PLUGIN_META = {
        "name": "nginx",
        "version": "1.0.0",
        "description": "Check nginx is running",
    }

    process_name = "nginx"
    # Or use pattern: process_pattern = r"nginx: master"
```

---

## Common Issues

### Plugin Not Loading

**Symptom**: Plugin doesn't appear in `curl http://localhost:8080/plugins`

**Checks**:
1. File is in `~/.config/swim/plugins/` with `.py` extension
2. File has valid Python syntax: `python -m py_compile hello_plugin.py`
3. `PLUGIN_META` dict exists with required fields
4. Check swims logs for error messages

### Command Not Found

**Symptom**: `swim host plugin:cmd` returns "command not found"

**Checks**:
1. Run `swim update host` to refresh cache
2. Verify command exists: `curl http://host:8080/plugins/plugin/commands`
3. Check command name spelling (use hyphens, not underscores)

### Connection Refused

**Symptom**: Can't connect to swims

**Checks**:
1. swims is running: `swims status`
2. Port matches config: `swim config get swims.port`
3. Firewall allows port
