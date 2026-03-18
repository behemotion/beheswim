# Research: Swims Plugin System & Global Configuration

**Feature Branch**: `002-swims-plugin-system`
**Date**: 2025-11-30

## Research Tasks

### 1. HTTP Server Framework for swims API

**Context**: swims needs HTTP endpoints for health checks, plugin commands, and command discovery. Must be lightweight per constitution NFR-004.

#### Options Evaluated

| Framework | Pros | Cons |
|-----------|------|------|
| **Python stdlib `http.server`** | Zero dependencies, built-in, simple | No async, limited routing, verbose for REST APIs |
| **Flask** | Mature, simple, well-documented | Sync-only, adds dependency (~100KB) |
| **FastAPI** | Modern, async, auto-OpenAPI docs, type hints | Larger dependency (uvicorn, pydantic), overkill for simple API |
| **aiohttp** | Async, lightweight, good for daemons | Less intuitive API, moderate complexity |
| **Starlette** | Lightweight async, minimal deps | Less convenient than FastAPI |

#### Decision: Python stdlib `http.server` with custom routing

**Rationale**:
1. **Zero additional dependencies** - aligns with constitution NFR-003/NFR-004 (minimal dependencies, lightweight agent)
2. **Already available** - Python 3.13 includes `http.server`
3. **Sufficient for use case** - swims needs only 5-6 endpoints, not a full REST framework
4. **Simple threading model** - `ThreadingHTTPServer` handles concurrent requests adequately for local agent

**Implementation Approach**:
- Use `http.server.ThreadingHTTPServer` for concurrent request handling
- Custom `BaseHTTPRequestHandler` subclass with route dispatching
- JSON request/response serialization with `json` module
- Path-based routing: `/health`, `/plugins`, `/plugins/{name}/commands`, `/execute`

**Alternatives Rejected**:
- FastAPI/Flask: Adds dependencies, violates constitution NFR-003
- aiohttp: Complexity not justified for simple agent API

---

### 2. Python Plugin Loading Mechanism

**Context**: Plugins are Python modules in `~/.config/swim/plugins/`. Need to discover, load, validate, and hot-reload them.

#### Options Evaluated

| Approach | Pros | Cons |
|----------|------|------|
| **importlib.util.spec_from_file_location** | Direct file loading, no package needed | Must manage sys.modules manually |
| **importlib.import_module** | Standard import mechanism | Requires plugins to be on sys.path |
| **pluggy** | Plugin framework with hooks | External dependency, overkill |
| **stevedore** | Entry-point based discovery | Requires setuptools, complex |

#### Decision: `importlib.util.spec_from_file_location`

**Rationale**:
1. **Zero dependencies** - uses Python stdlib only
2. **File-based discovery** - matches spec requirement of `~/.config/swim/plugins/` directory
3. **Hot-reload support** - can reload modules by re-importing
4. **Simple validation** - can check for required attributes before loading

**Implementation Approach**:
```python
import importlib.util
from pathlib import Path

def load_plugin(plugin_path: Path):
    spec = importlib.util.spec_from_file_location(
        plugin_path.stem,  # module name from filename
        plugin_path
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
```

**Plugin Interface** (plugins must provide):
- `PLUGIN_META`: dict with `name`, `version`, `description`
- `health_check() -> HealthCheckResult` (optional)
- `COMMANDS: dict[str, Callable]` (optional)

---

### 3. Plugin Timeout and Isolation

**Context**: Plugins must not block the main server or affect other plugins. FR-004 requires isolation, FR-005 requires timeout.

#### Decision: `concurrent.futures.ThreadPoolExecutor` with timeout

**Rationale**:
1. **Thread-based isolation** - each plugin runs in separate thread
2. **Built-in timeout** - `future.result(timeout=N)` handles timeouts
3. **No external dependencies** - uses `concurrent.futures` from stdlib
4. **Resource limits** - thread pool size limits concurrent plugin execution

**Implementation Approach**:
```python
from concurrent.futures import ThreadPoolExecutor, TimeoutError

executor = ThreadPoolExecutor(max_workers=10)

def run_plugin_check(plugin, timeout=5.0):
    future = executor.submit(plugin.health_check)
    try:
        return future.result(timeout=timeout)
    except TimeoutError:
        return HealthCheckResult(status="timeout", message="Plugin timed out")
```

---

### 4. Hot-Reload Mechanism

**Context**: FR-003 requires hot-reloading plugins without restart. Options: signal handler vs. API endpoint.

#### Decision: Both SIGHUP and API endpoint

**Rationale**:
- SIGHUP: Unix convention, works with `swims reload` or `kill -HUP`
- API endpoint: Enables remote reload via `swim <host> plugins:reload`

**Implementation**:
- `SIGHUP` handler calls `plugin_registry.reload_all()`
- `/reload` endpoint does the same
- Reload process: unload all → clear cache → rediscover → reload

---

### 5. Configuration Schema for Global Settings

**Context**: `swim config` command manages settings like `swims.port`, `swims.timeout`, etc.

#### Decision: Extend existing TOML config with `[settings]` section

**Rationale**:
- Consistent with existing `config.toml` format
- TOML already used for projects/servers
- Simple key-value with type validation

**Schema**:
```toml
[settings]
default_project = "hosts"

[settings.swims]
port = 8080
plugin_timeout = 5
command_timeout = 30
plugin_dir = "~/.config/swim/plugins"

[plugins.llama]
model_path = "/path/to/models"
```

---

## Summary

| Item | Decision | Dependencies Added |
|------|----------|-------------------|
| HTTP Server | Python `http.server` | None |
| Plugin Loading | `importlib.util` | None |
| Plugin Isolation | `concurrent.futures` | None |
| Hot-Reload | SIGHUP + API endpoint | None |
| Config Schema | Extended TOML `[settings]` | None |

**Total new dependencies**: 0 (all stdlib)

This approach fully aligns with constitution principles:
- NFR-003: Minimal dependencies ✓
- NFR-004: Lightweight agent ✓
- Split-package architecture maintained ✓
