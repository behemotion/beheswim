# Implementation Plan: Swim Server Management Ecosystem

**Branch**: `001-swim-server-manager` | **Date**: 2025-11-29 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/001-swim-server-manager/spec.md`

## Summary

Swim is a split-package server management ecosystem consisting of a CLI client (`swim`) for admin machines and an optional server-side agent (`swim_server`). The client provides SSH connection management, credential storage via system keyring, and health monitoring. The agent provides advanced metrics. Both components emphasize speed (<500ms startup), security (no plaintext passwords), and modularity (strict separation of concerns).

## Technical Context

**Language/Version**: Python 3.13+ (leveraging modern typing, performance improvements, built-in tomllib)
**Primary Dependencies**:
- `rich>=14.2.0` - Terminal UI with consistent theming
- `keyring>=25.7.0` - Cross-platform credential storage
- `paramiko>=4.0.0` - SSH transport and connection handling
- `click>=8.3.1` - CLI framework with autocompletion support
- `tomllib` (stdlib) - TOML configuration parsing (built-in since Python 3.11)

**Dev Dependencies**:
- `pytest>=9.0.1` - Testing framework
- `pytest-cov>=7.0.0` - Coverage plugin
- `pytest-mock>=3.15.1` - Mock wrapper for pytest
- `ruff>=0.14.3` - Fast Python linter and formatter

**Storage**: File-based TOML config in `~/.config/swim/` + system keyring for credentials
**Testing**: pytest with pytest-cov, integration tests with paramiko mocking
**Target Platform**: Linux and macOS (per FR-039)
**Project Type**: Single project with two distribution packages (swim client, swim_server agent)
**Performance Goals**:
- Client startup <500ms (FR-038)
- Tab completion <200ms (SC-008)
- Connection <5s (SC-002)
- Tier 1 health <10s, Tier 2 <30s (SC-006)

**Constraints**:
- Minimal dependencies (FR-040)
- Agent must be lightweight (FR-041)
- No plaintext passwords (FR-008)

**Scale/Scope**: Single-user CLI tool, 10-100 managed servers typical

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Verification |
|-----------|--------|--------------|
| I. Modular Architecture | ✅ PASS | Design uses ui.py, core/, commands/ structure |
| II. Security-First | ✅ PASS | Keyring for secrets, no plaintext, composite keys |
| III. CLI-Centric Design | ✅ PASS | Rich library, consistent theme, autocompletion |
| IV. Test-First Development | ✅ PASS | pytest with integration coverage planned |
| V. Split-Package Architecture | ✅ PASS | swim (client) and swim_server (agent) separate |
| VI. Simplicity & Performance | ✅ PASS | <500ms startup, minimal deps, YAGNI |

**Gate Result**: PASS - No violations. Proceed to Phase 0.

## Project Structure

### Documentation (this feature)

```text
specs/001-swim-server-manager/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output
└── tasks.md             # Phase 2 output (/speckit.tasks command)
```

### Source Code (repository root)

```text
# Client Package (swim)
swim/
├── __init__.py
├── __main__.py          # Entry point
├── ui.py                # Centralized visual styling (Constitution I)
├── core/
│   ├── __init__.py
│   ├── config.py        # Config file management (~/.config/swim/)
│   ├── keyring.py       # Credential storage wrapper
│   ├── ssh.py           # SSH transport via paramiko
│   ├── resolver.py      # Target resolution logic
│   ├── health.py        # Health check logic (Tier 1 & 2)
│   └── validation.py    # Network validation (ping, port checks)
└── commands/
    ├── __init__.py
    ├── connect.py       # swim <target> command
    ├── add.py           # swim add / swim init wizard
    ├── remove.py        # swim remove command
    ├── list.py          # swim list command
    └── sudo.py          # swim -s command

# Server Package (swim_server)
swim_server/
├── __init__.py
├── __main__.py          # Entry point for swims
├── daemon.py            # Background service
├── metrics.py           # CPU/RAM/service collection
├── api.py               # Optional HTTP/JSON API (port 8018)
└── cli.py               # swims start/status/stop commands

# Tests
tests/
├── conftest.py          # Shared fixtures
├── unit/
│   ├── test_config.py
│   ├── test_keyring.py
│   ├── test_resolver.py
│   └── test_ui.py
├── integration/
│   ├── test_ssh_connection.py
│   ├── test_add_wizard.py
│   └── test_health_check.py
└── contract/
    └── test_agent_protocol.py
```

**Structure Decision**: Single-project layout with two packages (swim, swim_server) sharing test infrastructure but no runtime dependencies. Follows Constitution V (Split-Package Architecture).

## Complexity Tracking

> No violations requiring justification.

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| N/A | N/A | N/A |
