# Plugin System Redesign — Design Document

**Date:** 2026-02-28
**Branch:** `004-plugin-system-redesign`
**Status:** Approved for implementation

---

## Problem Statement

The current plugin system works for a single homelab use case but has structural gaps that block
broader adoption: plugins can't be configured without hardcoded paths, there's no auth on the
HTTP API, long-running commands can't be cancelled, deployment is manual SFTP + SIGHUP, and
there's no canonical guide for writing new plugins.

This document specifies four independent phases that address all identified limitations.

---

## Scope

| Phase | Theme | Risk |
|-------|-------|------|
| 1 | Plugin developer experience | Low — additive changes |
| 2 | Deployment & lifecycle | Medium — new CLI commands |
| 3 | Auth & security | Low — opt-in, backward compatible |
| 4 | Advanced runtime | Medium — architectural extension |

Phases are independent and shippable in sequence. Phase 1 delivers the plugin development guide
and is the foundation the other phases build on.

---

## Phase 1 — Plugin Developer Experience

### 1a. Plugin-Specific Config Injection

**Problem:** Plugins hardcode paths and ports (e.g. `inference_plugin.py:46` reads
`~/llama/config/llama-model.conf` directly). There are no `[plugins.name]` sections in
`~/.config/swim/config.toml`.

**Design:**

Add optional `CONFIG_SCHEMA` dict to plugin contract. If present, the registry reads
`config.plugins.get(plugin_name, {})` from the loaded `Config` and validates it against the
schema at load time. Config is passed to the plugin via an optional `configure(config: dict) -> None`
call immediately after the module is imported and validated.

```python
# In plugin file
CONFIG_SCHEMA = {
    "llama_port":  {"type": int,  "default": 3340,                            "description": "llama.cpp HTTP port"},
    "model_conf":  {"type": str,  "default": "~/llama/config/llama-model.conf", "description": "Path to model config"},
    "llama_url":   {"type": str,  "default": "",                               "description": "Override full URL (optional)"},
}

def configure(config: dict) -> None:
    global LLAMA_URL, MODEL_CONF_PATH
    port = config["llama_port"]
    LLAMA_URL = config["llama_url"] or f"http://localhost:{port}"
    MODEL_CONF_PATH = Path(config["model_conf"]).expanduser()
```

```toml
# ~/.config/swim/config.toml
[plugins.inference]
llama_port = 3340
model_conf = "~/llama/config/llama-model.conf"
```

**Config schema field types:** `str`, `int`, `float`, `bool`. Optional fields omit `required`
(defaults to `False` when `default` is present).

**Registry changes:**
- `swim_server/plugins/base.py`: Add `ConfigField` dataclass (name, type, default, description, required)
- `swim_server/plugins/registry.py`: `_extract_config_schema()`, `_apply_plugin_config()` called from `load()`
- `swim/core/config.py`: Add `plugins: dict[str, dict[str, Any]]` to `SwimsSettings`
- `swim/commands/config.py`: Extend `config list` to show plugin config sections

**Backward compatibility:** Plugins without `CONFIG_SCHEMA` are unaffected. Config injection is
entirely opt-in.

---

### 1b. Logger Injection

**Problem:** Plugins use `print()` or `logging.getLogger(__name__)` with no integration into the
daemon log pipeline. Plugin logs are indistinguishable from daemon internals.

**Design:**

Add optional `set_logger(logger: logging.Logger) -> None` to plugin contract. If present, the
registry calls it immediately after `configure()` with a logger namespaced to
`swim_plugins.{plugin_name}`. The logger writes to the daemon's existing logging handlers.

```python
# In plugin file
_log: logging.Logger | None = None

def set_logger(logger: logging.Logger) -> None:
    global _log
    _log = logger

def health_check() -> HealthCheckResult:
    _log and _log.info("Running health check")
    ...
```

Daemon log output:
```
2026-02-28 12:34:56 INFO swim_plugins.inference Running health check
2026-02-28 12:34:57 INFO swim_plugins.inference llama.cpp healthy | qwen3_next_80b
```

**Registry changes:**
- `_extract_set_logger()` in `registry.py`
- Call `plugin.set_logger_fn(logger)` in `load()` after config injection
- `Plugin` dataclass gains `set_logger_fn: Callable | None` field

---

### 1c. Cooperative Cancellation

**Problem:** When a command's timeout fires, `future.result(timeout=T)` raises `FuturesTimeoutError`
but the thread keeps running. Inference:switch polling loops for 90s continue uninterrupted until
the thread eventually exits.

**Design:**

Inject a `threading.Event` as `_cancel` keyword argument into commands that declare it in their
signature. The registry creates the event before submitting to the executor, sets it when the
future times out, then waits up to 2s for cooperative exit.

```python
# In plugin
def switch(model: str, _cancel: threading.Event | None = None) -> CommandResult:
    for elapsed in range(90):
        if _cancel and _cancel.is_set():
            _restore_previous_model()
            return CommandResult(success=False, message="Cancelled during model switch", exit_code=130)
        time.sleep(1)
        if _is_server_healthy():
            return CommandResult(success=True, message=f"Switched to {model} in {elapsed}s")
    return CommandResult(success=False, message="Timeout: server did not become healthy")
```

**Registry execution change** (`registry.py:execute_command`):
```python
cancel_event = threading.Event()
future = self._executor.submit(command.execute, **args, _cancel=cancel_event)
try:
    result = future.result(timeout=timeout)
except FuturesTimeoutError:
    cancel_event.set()          # signal cooperative cancellation
    future.result(timeout=2.0)  # give 2s for clean exit
    result = CommandResult(success=False, message=f"Command timed out after {timeout}s", exit_code=124)
```

**Detection:** The registry inspects `inspect.signature(command.execute)` at load time. Commands
without `_cancel` in their signature receive `cancel_event` in kwargs only if the parameter
exists. No change required for existing commands.

---

### 1d. Richer Argument Types

**Problem:** Only `string`, `int`, `float`, `bool` supported. No enums (forces manual validation
in plugins), no lists, no path validation.

**Design:**

Extend `CommandArgument.type` to support:

| Type string | Python type | Validation |
|-------------|-------------|------------|
| `string` | `str` | (existing) |
| `int` | `int` | (existing) |
| `float` | `float` | (existing) |
| `bool` | `bool` | (existing) |
| `enum` | `str` | Must be in `choices` list |
| `list` | `list[str]` | JSON-encoded or comma-separated |
| `path` | `str` | Validated as filesystem path string (not existence) |

```python
# In plugin COMMANDS
"switch": {
    "description": "Switch active model",
    "arguments": [
        {
            "name": "model",
            "type": "enum",
            "choices": ["qwen3_next_80b", "qwen35_122b", "iquest_40b"],
            "required": True,
            "description": "Model name to switch to",
        }
    ],
    "execute": switch,
    "timeout_override": 120,
}
```

`choices` are cached by `swim update` and exposed in tab completion. Enum validation happens
server-side in `command.validate_args()` before execution.

**Changes:**
- `base.py:CommandArgument`: add `choices: list[str] | None = None`
- `base.py:validate_args()`: add enum and list validation branches
- `swim/core/config.py:CachedCommandArg`: add `choices: list[str] = field(default_factory=list)`
- `swim/commands/update.py`: cache `choices` in `_cache_commands()`

---

### 1e. Plugin Development Guide

**Output:** `docs/plugin-development-guide.md`

Sections:
1. **Quick start** — minimal working plugin in 20 lines
2. **Plugin contract** — every field explained with types and defaults
3. **CONFIG_SCHEMA** — declaring, typing, and using config
4. **Logger injection** — structured logging pattern
5. **Health checks** — HealthCheckResult, status values, metrics dict
6. **Commands** — COMMANDS dict structure, argument types, execute signatures
7. **Cancellation** — when to use `_cancel`, cleanup responsibilities
8. **CommandResult patterns** — success, failure, data dict conventions
9. **Long-running commands** — the polling pattern with cancellation
10. **Testing** — writing unit tests without real dependencies (mock patterns)
11. **Deployment** — `swim plugin install` workflow (Phase 2) + manual fallback
12. **Annotated reference** — fully commented minimal plugin

---

## Phase 2 — Deployment & Lifecycle

### 2a. Plugin Manifest (`plugin.toml`)

Optional sidecar file at `~/.config/swim/plugins/{name}.toml` (same stem as the `.py` file).

```toml
[plugin]
name        = "inference"
version     = "2.1.0"
author      = "Alex"
description = "llama.cpp inference management for AMD ROCm"
min_swims   = "0.2.0"

[plugin.config_defaults]
llama_port = 3340
model_conf = "~/llama/config/llama-model.conf"
```

Registry reads manifest if present. `min_swims` triggers a warning (not an error) if the running
swims version is below the declared minimum. `config_defaults` provides per-plugin defaults that
merge under user-supplied `[plugins.name]` values in `config.toml`.

**Backward compatibility:** Manifest is entirely optional. Plugins without a manifest load as before.

---

### 2b. `swim plugin` Command Group

New subcommand group added to the swim CLI.

```
swim plugin list [target]          List plugins on a server
swim plugin install <file> <target> Install plugin file(s) to a server and reload
swim plugin remove <name> <target>  Remove plugin from a server and reload
swim plugin reload <target>         Reload plugins on a server (SIGHUP or POST /reload)
swim plugin status <target>         Show plugin health (verbose /health)
```

**`swim plugin install` flow:**
1. Validate `file` exists and is `.py` (optionally with matching `.toml` manifest)
2. Open SSH connection to target server
3. SFTP upload `{file}.py` (and `{file}.toml` if present) to remote `~/.config/swim/plugins/`
4. POST `/reload` (or SIGHUP if HTTP unreachable)
5. GET `/plugins` to confirm plugin loaded
6. Print installed plugin name, version, command count

**`swim plugin remove` flow:**
1. POST `/execute` with hypothetical `swims:remove_plugin` — or use SSH to delete file + reload
2. Implementation: SSH rm + `/reload`

**`swim plugin list` output:**
```
strix-halo — 2 plugins
  inference  v2.1.0  6 commands  ✓ healthy  (llama.cpp healthy | qwen3_next_80b)
  abraxas    v1.0.0  2 commands  ✓ healthy
```

---

### 2c. Rollback on Failed Reload

Before `reload_all()` executes, snapshot the current plugin names and their file modification
times. If `loaded_count == 0` after reload (catastrophic failure — all plugins failed), log
a critical error and attempt to restore from the snapshot by re-importing the same file paths.

For partial failures (some plugins loaded, some failed), the daemon logs errors per-plugin and
continues with the successfully loaded set. No automatic rollback for partial failures — the
operator must fix the broken plugin.

**Registry change:**
```python
def reload_all(self) -> tuple[int, int]:
    snapshot = {name: plugin.file_path for name, plugin in self.plugins.items()}
    # ... existing reload logic ...
    if loaded == 0 and errors > 0:
        logger.critical("All plugins failed to load — attempting rollback")
        self._restore_snapshot(snapshot)
    return loaded, errors
```

---

## Phase 3 — Auth & Security

### 3a. Token-Based HTTP Auth

**Design:** Optional bearer token auth on the swims HTTP API. When `token` is set in
`[settings.swims]`, all requests except `GET /health` must include
`Authorization: Bearer <token>`. Requests without valid auth receive HTTP 401.

```toml
[settings.swims]
port  = 8018
token = ""   # empty = no auth (default, preserves current behavior)
```

The swim client stores the token per-server in the system keyring (key:
`swims_token:{project}:{alias}`). The `SwimsClient` reads it automatically.

**Server change (`routes.py`):**
```python
def _check_auth(self) -> bool:
    token = self.server.config.settings.swims.token
    if not token:
        return True   # auth disabled
    auth = self.headers.get("Authorization", "")
    return auth == f"Bearer {token}"
```

**Client changes:**
- `SwimsClient`: add `token: str | None` param, inject `Authorization` header
- `swim/commands/connect.py` (for future SSH tunnel): pass token through tunnel config
- `swim config set swims.token <value>`: sets token, also stores in keyring on remote via `swim plugin install`

### 3b. Rate Limiting

Simple sliding-window counter per source IP. Configurable via `max_requests_per_minute` in
`[settings.swims]`. Default 0 = unlimited. Returns HTTP 429 with `Retry-After` header.
Implemented as a `dict[str, deque[float]]` in the HTTP server (request timestamps per IP).

---

## Phase 4 — Advanced Runtime

### 4a. Async Job Model (Progress Streaming)

**Problem:** `inference:switch` runs for up to 90s with no feedback. Client just waits.

**Design:** Commands opt in to async execution by declaring `async_ok = True` in their
COMMANDS entry. When the client sends `POST /execute` with `?async=true`, the server:
1. Assigns a `job_id` (UUID)
2. Starts execution in the thread pool
3. Returns immediately: `{"job_id": "abc123", "status": "running"}`

Progress updates: the plugin writes to a `PluginJob` object injected as `_job` keyword arg:
```python
def switch(model: str, _job=None, _cancel=None) -> CommandResult:
    _job and _job.progress(10, "Updating config file")
    _set_default_model(model)
    _job and _job.progress(20, "Restarting llama-server")
    _systemctl(["restart", "llama-server"])
    for i in range(90):
        if _cancel and _cancel.is_set():
            return CommandResult(success=False, message="Cancelled")
        _job and _job.progress(20 + i, f"Waiting for server ({i}s)...")
        if _is_server_healthy():
            return CommandResult(success=True, message=f"Switched to {model}")
        time.sleep(1)
```

Client polling: `GET /jobs/{job_id}` returns current status, progress (0-100), message, and
result when complete. Results expire after 5 minutes.

**swim exec change:** `--async` flag: prints job_id then polls until done, showing progress bar.

### 4b. Graceful Reload

On SIGHUP, instead of immediately calling `reload_all()`:
1. Set `server.reloading = True` (new `/execute` requests return 503)
2. Wait up to 10s for `server.in_flight_count` to reach 0
3. Call `reload_all()`
4. Set `server.reloading = False`

`in_flight_count` is a thread-safe counter incremented on each `/execute` request start and
decremented on completion (including timeout/error paths).

---

## Plugin Development Guide (Summary)

The full guide lives at `docs/plugin-development-guide.md`. Key conventions:

**Minimal plugin:**
```python
"""My plugin description."""
from swim_server.plugins.base import CommandResult, HealthCheckResult, HealthStatus

PLUGIN_META = {
    "name": "myplugin",
    "version": "1.0.0",
    "description": "Does something useful",
    "author": "Alex",
}

def health_check() -> HealthCheckResult:
    return HealthCheckResult(status=HealthStatus.HEALTHY, message="OK")

def _do_thing(name: str) -> CommandResult:
    return CommandResult(success=True, message=f"Did {name}")

COMMANDS = {
    "do": {
        "description": "Do a thing",
        "arguments": [
            {"name": "name", "type": "string", "required": True, "description": "Thing name"},
        ],
        "execute": _do_thing,
    }
}
```

**Conventions:**
- Private helpers start with `_`
- `configure()` must be idempotent (called on every reload)
- `health_check()` must complete in under 5s (default timeout)
- `CommandResult.data` is for structured output (dict); `message` is human-readable
- Never raise from `execute` or `health_check` — return error result instead
- Use `subprocess.run()` not `subprocess.Popen()` + `shell=True`
- Atomic file writes: write to temp → `os.rename()`, never write in-place
- Long-running commands always check `_cancel` in their polling loops

---

## Data Model Changes

### `swim_server/plugins/base.py`

```python
@dataclass
class ConfigField:
    name: str
    type: type
    default: Any
    description: str = ""
    required: bool = False

@dataclass
class CommandArgument:
    name: str
    type: str = "string"
    required: bool = True
    default: Any = None
    description: str = ""
    choices: list[str] = field(default_factory=list)   # NEW: for enum type

@dataclass
class Plugin:
    meta: PluginMeta
    module: ModuleType
    file_path: Path
    health_check: Callable | None
    commands: dict[str, PluginCommand]
    status: PluginStatus
    configure_fn: Callable | None = None         # NEW
    set_logger_fn: Callable | None = None        # NEW
    config_schema: dict[str, ConfigField] = field(default_factory=dict)  # NEW
```

### `swim/core/config.py`

```python
@dataclass
class SwimsSettings:
    port: int = DEFAULT_SWIMS_PORT
    plugin_timeout: float = DEFAULT_PLUGIN_TIMEOUT
    command_timeout: float = DEFAULT_COMMAND_TIMEOUT
    plugin_dir: str = DEFAULT_PLUGIN_DIR
    token: str = ""                              # NEW: auth token
    max_requests_per_minute: int = 0             # NEW: rate limiting

@dataclass
class Config:
    ...
    plugins: dict[str, dict[str, Any]] = field(default_factory=dict)  # NEW: per-plugin config
```

### `swim/commands/` — New command

- `swim/commands/plugin.py`: `plugin_cmd` group with `list`, `install`, `remove`, `reload`, `status` subcommands
- `swim/commands/__init__.py`: register `plugin_cmd`

---

## File Changes Summary

| File | Change |
|------|--------|
| `swim_server/plugins/base.py` | `ConfigField`, `choices` on `CommandArgument`, `configure_fn`/`set_logger_fn` on `Plugin` |
| `swim_server/plugins/registry.py` | Config injection, logger injection, cancellation event, `_restore_snapshot()` |
| `swim_server/api/routes.py` | Auth check, rate limiting, job endpoints (Phase 4) |
| `swim_server/api/server.py` | `config` ref on server, `in_flight_count` (Phase 4) |
| `swim/core/config.py` | `plugins` dict on `Config`, `token`/`max_requests_per_minute` on `SwimsSettings` |
| `swim/commands/config.py` | Plugin config display in `config list` |
| `swim/commands/plugin.py` | **New** — `swim plugin` command group |
| `swim/commands/__init__.py` | Register `plugin_cmd` |
| `swim/core/swims_client.py` | `token` param, auth header injection |
| `docs/plugin-development-guide.md` | **New** — canonical plugin guide |
| `swim_server/plugins/examples/inference_plugin.py` | Refactor to use `CONFIG_SCHEMA`, `configure()`, `set_logger()`, `_cancel` |

---

## Testing Strategy

Each phase adds tests alongside implementation:

**Phase 1:**
- `tests/unit/test_plugin_config.py` — schema validation, config injection, defaults
- `tests/unit/test_plugin_logging.py` — logger injection, log capture
- `tests/unit/test_plugin_cancellation.py` — event set on timeout, cooperative exit
- `tests/unit/test_plugin_arg_types.py` — enum validation, choices enforcement
- Update `tests/unit/test_plugin_registry.py` for new Plugin fields

**Phase 2:**
- `tests/unit/test_plugin_manifest.py` — manifest parsing, version validation
- `tests/integration/test_plugin_install.py` — install/remove mock SFTP
- Update `tests/unit/test_plugin_registry.py` for rollback behavior

**Phase 3:**
- `tests/unit/test_swims_auth.py` — token validation, 401 response, bypass on /health

**Phase 4:**
- `tests/unit/test_plugin_jobs.py` — job creation, polling, expiry

---

## Non-Goals

- Plugin sandboxing / seccomp (deferred — requires significant OS-level work)
- Plugin marketplace / central registry (deferred — scope too large)
- Plugin inter-communication (deferred — use shared config or external state)
- gRPC transport (deferred — stdlib HTTP sufficient for current scale)
