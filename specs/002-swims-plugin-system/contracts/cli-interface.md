# CLI Interface Contract: Swims Plugin System

**Feature Branch**: `002-swims-plugin-system`
**Date**: 2025-11-30

## New Commands

### swim config

Manage global swim configuration settings.

```bash
# List all settings with current and default values
swim config list

# Get a specific setting
swim config get <key>
swim config get swims.port

# Set a specific setting
swim config set <key> <value>
swim config set swims.port 9090
swim config set swims.plugin_timeout 10

# Reset a setting to default
swim config reset <key>
swim config reset swims.port
```

**Exit Codes**:
- 0: Success
- 1: Invalid key or value
- 2: Configuration error

**Output Format** (using Rich theme):
```
# swim config list
╭─────────────────────────────────────────────────────────╮
│                    Swim Configuration                    │
╰─────────────────────────────────────────────────────────╯

  Key                     Current    Default
  ─────────────────────────────────────────────
  swims.port              9090       8018
  swims.plugin_timeout    5          5
  swims.command_timeout   30         30
  swims.plugin_dir        ~/.config/swim/plugins

# swim config get swims.port
swims.port = 9090

# swim config set swims.port 9090
✔ Set swims.port = 9090

# swim config set swims.port invalid
✖ Error: 'invalid' is not a valid port number

# swim config reset swims.port
✔ Reset swims.port to default (8018)
```

---

### swim update

Fetch and cache plugin commands from remote hosts.

```bash
# Update commands from a specific host
swim update <host>
swim update myserver

# Update commands from all configured hosts
swim update -a
swim update --all

# Update commands from all hosts in a project
swim update <project>
swim update production

# Update commands from specific host in project
swim update <host>@<project>
swim update web1@production
```

**Exit Codes**:
- 0: Success (all hosts updated)
- 1: Partial failure (some hosts unreachable)
- 2: Complete failure (no hosts updated)

**Output Format**:
```
# swim update myserver
╭─────────────────────────────────────────────────────────╮
│              Updating commands from myserver             │
╰─────────────────────────────────────────────────────────╯

  Fetching plugin list...
  Found 2 plugins: llama, system

  Plugin: llama (v1.0.0)
    ├─ load-model     Load a model into memory
    ├─ unload-model   Unload current model
    └─ status         Get current model status

  Plugin: system (v1.0.0)
    ├─ restart        Restart a service
    └─ logs           View service logs

✔ Cached 5 commands from myserver

# swim update -a
╭─────────────────────────────────────────────────────────╮
│              Updating commands from all hosts            │
╰─────────────────────────────────────────────────────────╯

  myserver ✔ 5 commands
  webserver ✔ 3 commands
  dbserver ⚠ Connection refused

✔ Updated 2/3 hosts (8 commands cached)
```

---

### swim \<host\> \<plugin\>:\<command\>

Execute a plugin command on a remote host.

```bash
# Execute command with no arguments
swim <host> <plugin>:<command>
swim myserver llama:status

# Execute command with arguments
swim <host> <plugin>:<command> [args...]
swim myserver llama:load-model mistral-7b
swim myserver system:restart nginx
swim myserver docker:exec --container web -- ls -la
```

**Argument Passing**:
- Positional arguments: `swim host plugin:cmd arg1 arg2`
- Named arguments: `swim host plugin:cmd --name value`
- Both: `swim host plugin:cmd arg1 --flag`

**Exit Codes**:
- 0: Command succeeded
- 1: Command failed (plugin returned error)
- 2: Connection failed (host unreachable)
- 3: Plugin/command not found
- 4: Invalid arguments
- 124: Command timed out

**Output Format**:
```
# swim myserver llama:status
╭─────────────────────────────────────────────────────────╮
│              llama:status on myserver                    │
╰─────────────────────────────────────────────────────────╯

  Model: mistral-7b
  Status: loaded
  Memory: 4.2 GB
  Requests: 1,234

# swim myserver llama:load-model mistral-7b
✔ Model 'mistral-7b' loaded successfully

# swim myserver llama:load-model nonexistent
✖ Error: Model 'nonexistent' not found

# swim myserver fake:command
✖ Error: Command 'fake:command' not found on myserver

  Available commands:
    llama:load-model    Load a model into memory
    llama:status        Get current model status
```

---

## Modified Commands

### swim health (Enhanced)

Existing command enhanced with verbose mode and plugin data.

```bash
# Standard health check (existing behavior + plugin status)
swim health <host>

# Verbose health check
swim health <host> -v
swim health <host> --verbose
```

**Output Format**:
```
# swim health myserver
╭─────────────────────────────────────────────────────────╮
│                Health Check: myserver                    │
╰─────────────────────────────────────────────────────────╯

  Status: ✔ Healthy

  System:
    CPU: 15.5%
    Memory: 42.3%
    Load: 0.5, 0.8, 1.2

  Plugins:
    llama ✔ healthy
    system ✔ healthy

# swim health myserver -v
╭─────────────────────────────────────────────────────────╮
│           Verbose Health Check: myserver                 │
╰─────────────────────────────────────────────────────────╯

  Status: ✔ Healthy
  Response Time: 45ms

  System:
    Hostname: myserver.local
    Uptime: 14d 6h 32m
    CPU: 15.5%
    Memory: 42.3% (8.2 GB / 16 GB)
    Load: 0.5, 0.8, 1.2

  Plugins:

  llama v1.0.0 [12ms]
    Status: ✔ healthy
    Message: Model loaded and ready
    Metrics:
      model: mistral-7b
      loaded: true
      memory_gb: 4.2

  system v1.0.0 [3ms]
    Status: ✔ healthy
    Message: All services running
    Warnings:
      ⚠ disk usage at 85%
```

---

## Error Messages

All error messages follow Rich theme conventions:

| Scenario | Message |
|----------|---------|
| Host unreachable | `✖ Error: Cannot connect to myserver (Connection refused)` |
| Plugin not found | `✖ Error: Plugin 'fake' not found on myserver` |
| Command not found | `✖ Error: Command 'fake' not found in plugin 'llama'` |
| Invalid argument | `✖ Error: Missing required argument 'model'` |
| Timeout | `✖ Error: Command timed out after 30s` |
| Invalid config key | `✖ Error: Unknown configuration key 'invalid.key'` |
| Invalid config value | `✖ Error: 'abc' is not a valid value for 'swims.port'` |

---

## Tab Completion

After `swim update`, the client caches commands for shell completion:

```bash
# Host completion (existing)
swim my<TAB>  →  myserver

# Plugin:command completion (new)
swim myserver ll<TAB>  →  llama:
swim myserver llama:<TAB>  →  llama:load-model  llama:status  llama:unload-model

# Config key completion
swim config get sw<TAB>  →  swims.port  swims.plugin_timeout  swims.command_timeout
```

---

## Configuration Keys

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `swims.port` | int | 8018 | HTTP server port for swims |
| `swims.plugin_timeout` | float | 5.0 | Health check timeout (seconds) |
| `swims.command_timeout` | float | 30.0 | Command execution timeout (seconds) |
| `swims.plugin_dir` | string | `~/.config/swim/plugins` | Plugin directory path |
