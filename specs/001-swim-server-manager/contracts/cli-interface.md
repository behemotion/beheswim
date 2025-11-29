# CLI Interface Contract: Swim

**Version**: 1.0.0 | **Date**: 2025-11-29

This document defines the command-line interface contract for the `swim` client and `swims` agent.

---

## Client Commands (swim)

### Connection

```
swim <target>
swim <target> --health
swim <target> --health --ssh
```

| Argument/Flag | Type | Required | Description |
|---------------|------|----------|-------------|
| `<target>` | string | Yes | Server target in format: `[user@]server[@project]` |
| `--health` | flag | No | Run health check instead of connecting |
| `--ssh` | flag | No | Force SSH tunnel for health check transport |

**Target Resolution Order**:
1. `server` → Search default project, then global
2. `server@project` → Specific project
3. `user@server` → Override default user
4. `user@server@project` → Full specification

**Exit Codes**:
- 0: Success
- 1: Connection failed
- 2: Server not found
- 3: Authentication failed

---

### Add Server / Project

```
swim add <alias>
swim add -p <project>
swim add -p <project> <alias>
swim add <user>@<alias>
swim init                          # Alias for 'swim add'
```

| Argument/Flag | Type | Required | Description |
|---------------|------|----------|-------------|
| `<alias>` | string | Conditional | Server alias to add |
| `-p, --project` | string | No | Project name (create if not exists) |
| `<user>@<alias>` | string | No | Add credentials for specific user on existing server |

**Wizard Flow** (when adding server):
1. Prompt: Address (IP/Hostname) → Validate: ICMP ping (warn on fail)
2. Prompt: SSH Port (default: 22) → Validate: TCP connect (error on fail)
3. Prompt: Username → No validation
4. Prompt: SSH Password (secure input) → Store in keyring
5. Prompt: Sudo Password (secure input) → Store in keyring
6. Action: Test SSH login

**Exit Codes**:
- 0: Success
- 1: Wizard cancelled
- 2: Validation failed (e.g., port unreachable)
- 3: Keyring unavailable

---

### Remove Server / Project

```
swim remove <alias>
swim remove <alias> --force
swim remove -p <project>
swim remove -p <project> --force
```

| Argument/Flag | Type | Required | Description |
|---------------|------|----------|-------------|
| `<alias>` | string | Conditional | Server alias to remove |
| `-p, --project` | string | No | Project to remove |
| `--force` | flag | No | Skip confirmation prompt |

**Confirmation Prompts** (unless `--force`):
- Server: "Remove server '{alias}' from project '{project}'? [y/N]"
- Project: "Remove project '{project}' and all {n} servers? [y/N]"

**Exit Codes**:
- 0: Success
- 1: Cancelled
- 2: Not found

---

### List Infrastructure

```
swim list
swim list -p
swim list <project>
```

| Argument/Flag | Type | Required | Description |
|---------------|------|----------|-------------|
| `-p, --projects` | flag | No | List projects only |
| `<project>` | string | No | List servers in specific project |

**Output Formats**:
- `swim list`: Tree view of all projects and servers
- `swim list -p`: Table of project names
- `swim list <project>`: Table of servers in project

**Exit Codes**:
- 0: Success
- 2: Project not found

---

### Sudo Password Management

```
swim -s <target>
```

| Argument/Flag | Type | Required | Description |
|---------------|------|----------|-------------|
| `-s, --sudo` | flag | Yes | Update sudo password mode |
| `<target>` | string | Yes | Server target |

**Flow**:
1. Resolve target
2. Prompt: New sudo password (secure input)
3. Store in keyring with `:sudo` suffix

**Exit Codes**:
- 0: Success
- 2: Server not found
- 3: Keyring unavailable

---

### Global Flags

| Flag | Description |
|------|-------------|
| `--version` | Show version and exit |
| `--help` | Show help message and exit |

---

## Agent Commands (swims)

### Start Daemon

```
swims start
swims start --port <port>
swims start --foreground
```

| Argument/Flag | Type | Required | Description |
|---------------|------|----------|-------------|
| `--port` | integer | No | HTTP API port (default: 8018, 0 to disable) |
| `--foreground` | flag | No | Run in foreground (don't daemonize) |

**Exit Codes**:
- 0: Started successfully
- 1: Already running
- 2: Port in use

---

### Stop Daemon

```
swims stop
```

**Exit Codes**:
- 0: Stopped successfully
- 1: Not running

---

### Status

```
swims status
swims status --json
```

| Argument/Flag | Type | Required | Description |
|---------------|------|----------|-------------|
| `--json` | flag | No | Output as JSON (for client consumption) |

**Human Output** (default):
```
Swim Agent v1.0.0
Status: Running
Uptime: 1d 2h 30m

CPU:    45.2%
Memory: 62.1% (3.1 GB / 8 GB)
Load:   1.2, 0.8, 0.5

Services:
  ✔ nginx     running
  ✔ postgres  running
  ✖ redis     stopped
```

**JSON Output** (`--json`):
See `agent-api.yaml` schema for HealthStatus.

**Exit Codes**:
- 0: Success
- 1: Agent not running

---

## Shell Completion

### Installation

```bash
# Bash
swim --install-completion bash

# Zsh
swim --install-completion zsh

# Fish
swim --install-completion fish
```

### Completion Behavior

| Context | Type | Source |
|---------|------|--------|
| Commands | Static | Hardcoded list |
| Flags | Static | Hardcoded per command |
| Server aliases | Dynamic | Config file lookup |
| Project names | Dynamic | Config file lookup |

**Performance**: Completion must return within 200ms (SC-008).

---

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `SWIM_CONFIG` | Override config file path | `~/.config/swim/config.toml` |
| `SWIM_NO_COLOR` | Disable colored output | unset |
| `SWIM_DEBUG` | Enable debug logging | unset |

---

## Output Theming

All output follows the Rich theme defined in Constitution III:

| Element | Style |
|---------|-------|
| Prompts | Bold white |
| Headers | Cyan panel |
| Success | Bold green + ✔ |
| Error | Bold red + ✖ |
| Warning | Yellow + ⚠ |
| Lists | Table or Tree |
