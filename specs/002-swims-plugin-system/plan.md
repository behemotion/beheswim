# Implementation Plan: Swims Plugin System & Global Configuration

**Branch**: `002-swims-plugin-system` | **Date**: 2025-11-30 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `/specs/002-swims-plugin-system/spec.md`

## Summary

Extend swims (server agent) with a plugin system that allows third-party health checks and remote commands, plus add `swim config` command for global settings management. Plugins are Python modules discovered from `~/.config/swim/plugins/`, providing both health check data and executable commands. The swim client can discover, cache, and execute plugin commands remotely via `swim <host> <plugin>:<command>` syntax.

## Technical Context

**Language/Version**: Python 3.13+ (per pyproject.toml)
**Primary Dependencies**:
- Client (swim): click, rich, keyring, paramiko
- Server (swim_server): psutil, Python stdlib `http.server` (no new deps per research.md)
**Storage**: TOML config files (`~/.config/swim/config.toml`), plugin files in `~/.config/swim/plugins/`
**Testing**: pytest with pytest-cov, pytest-mock
**Target Platform**: macOS, Linux (POSIX systems)
**Project Type**: Split-package (swim client CLI + swim_server agent daemon)
**Performance Goals**:
- Client startup <500ms (per constitution NFR-001)
- Plugin command round-trip <2s (per SC-008)
- Health check timeout default 5s (per FR-005)
**Constraints**:
- Minimal client dependencies (per constitution NFR-003)
- Lightweight agent (per constitution NFR-004)
- No sandboxing - plugins have full system access
**Scale/Scope**: 10+ plugins loaded concurrently (per SC-002), hot-reload <5s (per SC-006)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Modular Architecture | ✅ PASS | Plugin system in `swim_server/plugins/`, config command in `swim/commands/config.py`, UI via `ui.py` |
| II. Security-First | ✅ PASS | Plugins trusted (author responsibility per clarification), no credentials exposed via API |
| III. CLI-Centric Design | ✅ PASS | Rich theme for output, `swim config` follows existing CLI patterns |
| IV. Test-First Development | ✅ PASS | TDD required per constitution, plugin tests in `tests/unit/test_plugins.py` |
| V. Split-Package Architecture | ✅ PASS | Plugins in swim_server only, config command in swim client, communication via HTTP API |
| VI. Simplicity & Performance | ✅ PASS | Startup <500ms, minimal dependencies, no premature abstractions |

## Project Structure

### Documentation (this feature)

```text
specs/002-swims-plugin-system/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output (API contracts)
│   └── swims-api.yaml   # OpenAPI spec for swims HTTP endpoints
└── tasks.md             # Phase 2 output (/speckit.tasks command)
```

### Source Code (repository root)

```text
swim/                        # Client package (existing)
├── __init__.py
├── __main__.py
├── ui.py                    # Rich theme (existing)
├── core/
│   ├── config.py            # MODIFY: Add global settings support
│   ├── keyring_manager.py   # Existing
│   ├── resolver.py          # Existing
│   ├── ssh.py               # Existing
│   ├── health.py            # Existing
│   └── swims_client.py      # NEW: HTTP client for swims API
└── commands/
    ├── __init__.py
    ├── config.py            # NEW: swim config command
    ├── update.py            # NEW: swim update command
    └── execute.py           # NEW: swim <host> <plugin>:<cmd> handling

swim_server/                 # Agent package (existing)
├── __init__.py
├── __main__.py
├── daemon.py                # MODIFY: Add HTTP server
├── metrics.py               # Existing
├── cli.py                   # Existing
├── api/                     # NEW: HTTP API layer
│   ├── __init__.py
│   ├── server.py            # HTTP server setup
│   ├── routes.py            # API endpoints
│   └── schemas.py           # Request/response models
└── plugins/                 # NEW: Plugin system
    ├── __init__.py
    ├── base.py              # Plugin base class
    ├── registry.py          # Plugin discovery and loading
    ├── builtin/             # Built-in plugin types
    │   ├── __init__.py
    │   ├── http_check.py    # HTTPHealthCheck base
    │   ├── tcp_check.py     # TCPHealthCheck base
    │   └── process_check.py # ProcessHealthCheck base
    └── examples/            # Example plugins for documentation
        └── hello_plugin.py

tests/
├── unit/
│   ├── test_plugins.py      # NEW: Plugin system tests
│   ├── test_plugin_registry.py  # NEW: Registry tests
│   ├── test_config_command.py   # NEW: Config command tests
│   └── test_swims_api.py    # NEW: API endpoint tests
├── integration/
│   └── test_plugin_execution.py # NEW: End-to-end plugin tests
└── contract/
    └── test_api_contract.py # NEW: API schema validation
```

**Structure Decision**: Follows existing split-package architecture. New code extends existing modules (`swim/core/config.py`, `swim_server/daemon.py`) and adds new subpackages (`swim_server/plugins/`, `swim_server/api/`).

## Complexity Tracking

> No constitution violations. All principles pass.
