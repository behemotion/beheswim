# Data Model: Swim Server Management Ecosystem

**Branch**: `001-swim-server-manager` | **Date**: 2025-11-29

## Overview

This document defines the data entities, their attributes, relationships, and validation rules for the Swim ecosystem.

---

## Entities

### 1. Project

A logical grouping tag for organizing servers.

| Attribute | Type | Constraints | Description |
|-----------|------|-------------|-------------|
| name | string | Required, unique, 1-64 chars, alphanumeric + hyphen/underscore | Project identifier |
| is_default | boolean | Only one project can be default | Marks the default project (initially "hosts") |
| created_at | datetime | Auto-generated | When the project was created |

**Validation Rules**:
- Name must match pattern: `^[a-zA-Z][a-zA-Z0-9_-]{0,63}$`
- Cannot delete project with `is_default=true` without reassigning default
- Deleting a project removes all contained servers and their credentials

**State Transitions**: None (static entity)

---

### 2. Server

A distinct infrastructure node managed by Swim.

| Attribute | Type | Constraints | Description |
|-----------|------|-------------|-------------|
| alias | string | Required, unique within project, 1-64 chars | Server identifier |
| project | string | Required, must reference existing Project | Parent project name |
| address | string | Required, valid IP or hostname | Server address |
| port | integer | 1-65535, default: 22 | SSH port |
| default_user | string | Required, 1-32 chars | Default SSH username |
| ssh_key_path | string | Optional, valid file path | Path to SSH private key |
| created_at | datetime | Auto-generated | When the server was added |
| updated_at | datetime | Auto-updated on modification | Last modification time |

**Validation Rules**:
- Alias must match pattern: `^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$`
- Alias uniqueness is scoped to project (same alias allowed in different projects)
- Address must be valid IPv4, IPv6, or resolvable hostname
- Port must be in valid TCP range (1-65535)
- SSH key path, if provided, must be a valid readable file

**State Transitions**: None (static entity)

---

### 3. Credential

Securely stored authentication data in system keyring.

| Attribute | Type | Constraints | Description |
|-----------|------|-------------|-------------|
| composite_key | string | Format: `{project}:{server_alias}:{user}` | Unique identifier in keyring |
| password | string | Encrypted by keyring | SSH password |
| service | string | Always "swim" | Keyring service name |

**Sudo Credential** (separate entry):

| Attribute | Type | Constraints | Description |
|-----------|------|-------------|-------------|
| composite_key | string | Format: `{project}:{server_alias}:{user}:sudo` | Unique identifier for sudo |
| password | string | Encrypted by keyring | Sudo password |
| service | string | Always "swim" | Keyring service name |

**Validation Rules**:
- Credentials are never stored in config files (FR-008)
- Composite key format must be strictly followed
- Password MAY be empty if server has `ssh_key_path` configured (SSH key-only authentication per FR-042)

**State Transitions**:
- Created: During `swim add` wizard or inline re-auth
- Updated: Via `swim add user@server` or inline re-auth prompt
- Deleted: When associated server is removed (FR-046)

---

### 4. HealthStatus (Runtime only, not persisted)

Health check results for a server.

| Attribute | Type | Description |
|-----------|------|-------------|
| server_alias | string | Reference to server |
| tier1 | Tier1Status | Client-side health check results |
| tier2 | Tier2Status | Optional | Agent-side health check results |
| checked_at | datetime | When the check was performed |

**Tier1Status**:

| Attribute | Type | Description |
|-----------|------|-------------|
| ping_ok | boolean | ICMP ping successful |
| ping_latency_ms | float | Optional | Ping round-trip time |
| ssh_port_ok | boolean | TCP connection to SSH port successful |

**Tier2Status**:

| Attribute | Type | Description |
|-----------|------|-------------|
| available | boolean | Agent responded |
| cpu_percent | float | CPU usage percentage |
| memory_percent | float | Memory usage percentage |
| services | dict[str, str] | Service name → status mapping |

---

## Relationships

```
┌─────────────┐       1:N       ┌─────────────┐
│   Project   │────────────────▶│   Server    │
└─────────────┘                 └─────────────┘
                                       │
                                       │ 1:N
                                       ▼
                                ┌─────────────┐
                                │ Credential  │
                                │  (keyring)  │
                                └─────────────┘
```

- **Project → Server**: One project contains zero or more servers. Cascade delete.
- **Server → Credential**: One server has zero or more user credentials. Cascade delete via keyring cleanup.

---

## Configuration File Schema

Location: `~/.config/swim/config.toml`

```toml
# Root-level settings
[settings]
default_project = "hosts"

# Projects section
[projects]

[projects.hosts]
# Servers in default "hosts" project

[projects.hosts.servers]

[projects.hosts.servers.web-01]
address = "192.168.1.10"
port = 22
user = "admin"
ssh_key = "~/.ssh/id_rsa"

[projects.hosts.servers.db-01]
address = "192.168.1.20"
port = 22
user = "postgres"

# Another project
[projects.production]

[projects.production.servers]

[projects.production.servers.api-01]
address = "10.0.1.5"
port = 22
user = "deploy"
```

**Schema Validation**:
- `settings.default_project` must reference an existing project key
- Each server must have `address` and `user`
- `port` defaults to 22 if not specified
- `ssh_key` is optional

---

## Keyring Schema

Service: `swim`

| Username Pattern | Content |
|------------------|---------|
| `{project}:{alias}:{user}` | SSH password |
| `{project}:{alias}:{user}:sudo` | Sudo password |

Example entries:
```
Service: swim
Username: hosts:web-01:admin        → Password: ********
Username: hosts:web-01:admin:sudo   → Password: ********
Username: production:api-01:deploy  → Password: ********
```

---

## Agent Status Schema

Response from `swims status --json`:

```json
{
  "version": "1.0.0",
  "hostname": "web-01.example.com",
  "uptime_seconds": 86400,
  "cpu_percent": 45.2,
  "memory_percent": 62.1,
  "memory_total_mb": 8192,
  "memory_available_mb": 3104,
  "load_average": [1.2, 0.8, 0.5],
  "services": {
    "nginx": "running",
    "postgres": "running",
    "redis": "stopped"
  },
  "timestamp": "2025-11-29T10:30:00Z"
}
```

---

## Index / Lookup Patterns

| Query | Method |
|-------|--------|
| Find server by alias (default project first, then global) | Iterate projects in order: default first |
| Find all servers matching alias | Collect from all projects, return list |
| Get credential for server+user | Keyring lookup: `swim`, `{project}:{alias}:{user}` |
| List all projects | Read `[projects]` keys from config |
| List servers in project | Read `[projects.{name}.servers]` keys |

---

## Data Integrity Rules

1. **Referential Integrity**: Server must belong to existing project
2. **Cascade Delete**: Removing project removes all servers; removing server removes all credentials
3. **Atomic Writes**: Config file writes use temp file + rename pattern
4. **No Orphans**: Credentials without matching server should be cleaned up
5. **Default Project**: Exactly one project must be marked default at all times
