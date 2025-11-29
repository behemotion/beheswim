# Research: Swim Server Management Ecosystem

**Branch**: `001-swim-server-manager` | **Date**: 2025-11-29

## Overview

This document captures technical research and decisions made during the planning phase. All NEEDS CLARIFICATION items from Technical Context have been resolved.

---

## 1. CLI Framework Selection

### Decision: Click

**Rationale**: Click provides the best balance of features for Swim's requirements:
- Native shell completion support (both static and dynamic)
- Decorator-based command definition aligns with modular architecture
- Lazy loading support for <500ms startup
- Rich integration is straightforward
- Well-documented, widely adopted

**Alternatives Considered**:

| Framework | Pros | Cons | Rejected Because |
|-----------|------|------|------------------|
| Typer | Modern, type hints | Built on Click, extra layer | Additional dependency, no unique benefit |
| argparse | stdlib, no deps | Manual completion, verbose | Dynamic completion complex to implement |
| Fire | Auto-generation | Less control over UX | Insufficient customization for wizard flows |

---

## 2. SSH Library Selection

### Decision: Paramiko

**Rationale**: Paramiko is the standard Python SSH library with:
- Pure Python implementation (no system dependencies)
- Support for password and key-based auth
- Interactive session support for `swim <target>`
- SFTP capabilities if needed later
- Well-tested, production-proven

**Alternatives Considered**:

| Library | Pros | Cons | Rejected Because |
|---------|------|------|------------------|
| Fabric | Higher-level API | Heavier, designed for automation | Overkill for interactive sessions |
| asyncssh | Async support | Requires async architecture | Unnecessary complexity for CLI |
| subprocess + ssh | No deps | Less control, OS-dependent | Platform inconsistencies, harder testing |

**Best Practices**:
- Use `paramiko.SSHClient` with `AutoAddPolicy` for initial connect, but store host keys after first connection
- Implement connection pooling for health checks (reuse connections)
- Handle `AuthenticationException` gracefully for inline password retry

---

## 3. Keyring Integration

### Decision: keyring library with service name "swim"

**Rationale**: The `keyring` library provides:
- Cross-platform support (macOS Keychain, Linux Secret Service, Windows Credential Locker)
- Automatic backend detection
- Simple get/set/delete API

**Implementation Pattern**:
```python
# Composite key format: Project:ServerAlias:User
service = "swim"
username = f"{project}:{server_alias}:{user}"
keyring.set_password(service, username, password)
```

**Fallback Strategy** (per clarification):
1. If keyring unavailable → offer SSH key-only auth
2. If no SSH key → prompt each time (with warning)

**Best Practices**:
- Test keyring availability at startup with a probe operation
- Cache keyring availability status to avoid repeated probes
- Use separate service entries for sudo passwords: `swim:sudo`

---

## 4. Configuration File Format

### Decision: TOML

**Rationale**: TOML is ideal for CLI tool configuration:
- Human-readable and editable
- Native Python 3.11+ support via `tomllib`
- Hierarchical structure suits project/server organization
- Better than JSON for manual editing, better than YAML for simplicity

**File Structure**:
```toml
# ~/.config/swim/config.toml
[projects.hosts]
default = true

[projects.hosts.servers.web-01]
address = "192.168.1.10"
port = 22
user = "admin"
ssh_key = "~/.ssh/id_rsa"

[projects.production.servers.db-01]
address = "10.0.1.5"
port = 22
user = "dbadmin"
```

**Best Practices**:
- Use `tomli` for Python <3.11 compatibility during testing
- Atomic writes (write to temp file, then rename) to prevent corruption
- Create config directory on first run with appropriate permissions (0700)

---

## 5. Terminal UI with Rich

### Decision: Centralized theme in ui.py

**Rationale**: Rich provides all required styling capabilities:
- Panel for headers (cyan)
- Console markup for colored text
- Table for list views
- Tree for hierarchical infrastructure view
- Prompt for interactive input

**Theme Implementation**:
```python
# swim/ui.py
from rich.console import Console
from rich.theme import Theme

SWIM_THEME = Theme({
    "prompt": "bold white",
    "header": "cyan",
    "success": "bold green",
    "error": "bold red",
    "warning": "yellow",
})

console = Console(theme=SWIM_THEME)
```

**Best Practices**:
- All output via `ui.console.print()` - no raw print()
- Use `rich.prompt.Prompt` for user input
- Use `rich.prompt.Confirm` for yes/no questions
- Use `getpass` for password input (security, no echo)

---

## 6. Shell Autocompletion

### Decision: Click shell completion with custom completer

**Rationale**: Click provides built-in completion infrastructure:
- Static completion for commands/flags is automatic
- Dynamic completion via custom `shell_complete` parameter
- Supports bash, zsh, fish

**Implementation Pattern**:
```python
def complete_servers(ctx, param, incomplete):
    """Dynamic completion for server aliases."""
    config = load_config()
    servers = get_all_server_aliases(config)
    return [s for s in servers if s.startswith(incomplete)]

@click.argument('target', shell_complete=complete_servers)
def connect(target):
    ...
```

**Performance Requirement**: Completion must return in <200ms (SC-008)
- Load config lazily
- Cache completion results for current shell session
- Use minimal parsing (just read server names, not full config)

---

## 7. Agent Communication Protocol

### Decision: Dual-mode (SSH default, HTTP optional)

**Rationale** (per clarification):
- SSH command execution is default - no additional ports needed
- HTTP API optional for environments where direct port access is preferred

**SSH Mode** (default):
```bash
# Client executes over SSH:
ssh user@host "swims status --json"

# Returns JSON:
{
  "cpu_percent": 45.2,
  "memory_percent": 62.1,
  "services": {"nginx": "running", "postgres": "running"}
}
```

**HTTP Mode** (optional, port 8018):
```
GET http://host:8018/status
Content-Type: application/json
```

**Best Practices**:
- Agent auto-detects if HTTP mode is enabled via config file
- Client tries SSH first, then HTTP if configured
- HTTP API should require authentication (future consideration)

---

## 8. Health Check Implementation

### Decision: Tiered approach with async execution

**Tier 1 (Client-only)**:
- ICMP ping via subprocess (`ping -c 1 -W 1`)
- TCP port check via socket connect

**Tier 2 (Agent)**:
- Metrics collected via psutil on agent
- Returned as JSON via SSH or HTTP

**Best Practices**:
- Run ping and port check in parallel (ThreadPoolExecutor)
- Timeout: Tier 1 = 10s total, Tier 2 = 30s total
- Cache Tier 2 results for 30 seconds to reduce SSH overhead

---

## 9. Project Packaging

### Decision: Two separate packages with shared pyproject.toml sections

**Client Package (swim)**:
```toml
[project.scripts]
swim = "swim.__main__:main"

[project.optional-dependencies]
dev = ["pytest", "pytest-cov", "ruff"]
```

**Agent Package (swim_server)**:
```toml
[project.scripts]
swims = "swim_server.__main__:main"
```

**Distribution**:
- Client: `uv tool install swim`
- Agent: `pip install swim-server` or system package

**Best Practices**:
- Use `pyproject.toml` with hatchling or setuptools backend
- Separate version files or use `importlib.metadata`
- Agent has no dependency on client package

---

## 10. Testing Strategy

### Decision: pytest with fixtures for mocking

**Unit Tests**:
- Mock keyring, paramiko, file I/O
- Test each module in isolation
- Target: >90% coverage for core/

**Integration Tests**:
- Use pytest-docker or manual setup for SSH tests
- Test wizard flows with mock stdin
- Test config persistence with temp directories

**Contract Tests**:
- Verify agent JSON schema matches client expectations
- Test both SSH and HTTP protocols

**Best Practices**:
- Use `tmp_path` fixture for config file tests
- Use `monkeypatch` for environment variables
- Use `pytest-mock` for SSH mocking
- TDD as per Constitution IV: tests written first

---

## Summary

All technical decisions have been made. No NEEDS CLARIFICATION items remain. The implementation can proceed to Phase 1 (Design & Contracts).

| Category | Decision | Key Factor |
|----------|----------|------------|
| CLI Framework | Click | Native completion, lazy loading |
| SSH Library | Paramiko | Pure Python, interactive sessions |
| Keyring | keyring library | Cross-platform, simple API |
| Config Format | TOML | Human-editable, Python 3.11 native |
| Terminal UI | Rich | Theming, tables, trees |
| Completion | Click + custom | Dynamic server completion |
| Agent Protocol | SSH default + HTTP optional | Flexibility per environment |
| Health Checks | Tiered (Tier 1 client, Tier 2 agent) | Works with/without agent |
| Packaging | Two packages | Split per Constitution V |
| Testing | pytest + mocks | TDD per Constitution IV |
