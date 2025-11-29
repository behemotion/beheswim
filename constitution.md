# Swim Project Constitution

Core principles and guidelines for the Swim project.

## Mission

Swim provides a simple, secure SSH connection manager for managing servers across multiple projects.

## Core Principles

### 1. Security First

- **Credentials in keyring only**: Never store passwords or sensitive data in configuration files
- **SSH key support**: Prefer key-based authentication over passwords
- **Composite key format**: Use `project:alias:user` for credential isolation
- **No secrets in logs**: Never log or display credentials

### 2. Simplicity Over Features

- **Minimal interface**: `swim <target>` is the primary use case
- **Sensible defaults**: Works out of the box with minimal configuration
- **Progressive complexity**: Advanced features available but not required
- **Single responsibility**: Each command does one thing well

### 3. Reliability

- **Atomic config writes**: Use temp file + rename to prevent corruption
- **Health checks before action**: Verify connectivity before SSH operations
- **Graceful degradation**: Continue with available features when optional ones fail
- **Clear error messages**: Tell users what went wrong and how to fix it

### 4. User Experience

- **All UI through ui.py**: Consistent styling via Rich theme
- **Never raw print()**: All output through centralized UI module
- **Status indicators**: Clear visual feedback for success/warning/error states
- **Exit codes matter**: Return appropriate codes for scripting

### 5. Code Quality

- **Python 3.13+**: Leverage modern typing and features
- **TDD mandatory**: Write tests first, then implementation
- **Ruff for linting**: Consistent code style enforcement
- **Type hints everywhere**: Full typing for IDE support and documentation

## Architecture Decisions

### Two-Package Design

- **swim**: Client package for managing and connecting to servers
- **swim_server**: Agent package installed on remote servers for health monitoring

### Health Check Tiers

- **Tier 1**: Network checks (ping, port) - no credentials required
- **Tier 2**: Agent checks (CPU, memory, load) - requires SSH access

### Configuration

- **TOML format**: Human-readable, widely supported
- **XDG compliance**: Config stored in `~/.config/swim/`
- **Project-based organization**: Servers grouped by project

## Development Guidelines

### Testing

- Unit tests: >90% coverage for core/
- Integration tests: Component interactions with mocks
- Contract tests: API/protocol validation

### Dependencies

Core (swim):
- click: CLI framework
- rich: Terminal output
- keyring: Credential storage
- paramiko: SSH connections

Server (swim_server):
- psutil: System metrics

### Versioning

- Semantic versioning (MAJOR.MINOR.PATCH)
- Current: 0.1.0 (alpha development)
