# swims Plugin Development Guide

> **Version:** 1.0 | **Applies to:** swims 0.3.0+

Plugins are plain Python files placed in `~/.config/swim/plugins/`. The swims daemon discovers them on startup and on `SIGHUP`/reload. Each plugin file is imported as a module named `swim_plugins.<stem>` and inspected for well-known module-level names.

---

## 1. Quick start

A valid plugin needs only `PLUGIN_META`. Everything else is optional.

```python
"""My plugin — one-line description."""
from swim_server.plugins.base import CommandResult, HealthCheckResult, HealthStatus

PLUGIN_META = {
    "name": "myplugin",       # alphanumeric + underscore, starts with letter, unique
    "version": "1.0.0",       # semver (MAJOR.MINOR.PATCH)
    "description": "Does something useful",
    "author": "Your Name",    # optional
}


def health_check() -> HealthCheckResult:
    return HealthCheckResult(status=HealthStatus.HEALTHY, message="All good")


def _greet(name: str) -> CommandResult:
    return CommandResult(success=True, message=f"Hello, {name}!")


COMMANDS = {
    "greet": {
        "description": "Greet someone",
        "arguments": [
            {"name": "name", "type": "string", "required": True, "description": "Name to greet"},
        ],
        "execute": _greet,
    }
}
```

Deploy and test:

```bash
# Upload plugin file and trigger hot-reload
scp myplugin.py user@host:~/.config/swim/plugins/
ssh user@host 'kill -HUP $(cat /tmp/swims.pid)'

# Run a command
swim exec myserver myplugin:greet name=World

# Check health
swim health myserver --verbose
```

---

## 2. Plugin contract reference

The registry inspects these module-level names. All are optional except `PLUGIN_META`.

| Name | Type | Required | When it is called |
|---|---|---|---|
| `PLUGIN_META` | `dict` | **Yes** | On plugin discovery |
| `COMMANDS` | `dict[str, dict]` | No | On command discovery |
| `CONFIG_SCHEMA` | `dict[str, dict]` | No | At load time, drives config injection |
| `configure(config)` | `Callable[[dict], None]` | No | After config is validated and merged |
| `set_logger(logger)` | `Callable[[logging.Logger], None]` | No | After `configure()` |
| `health_check()` | `Callable[[], HealthCheckResult]` | No | Health polling (parallel, 5 s timeout) |

`PLUGIN_META` must contain `name`, `version`, and `description`. `name` must match `^[a-zA-Z][a-zA-Z0-9_]*$`. `version` must be semver (`1.0.0` or `1.0.0-rc1`). `author` is optional.

`configure()` is called only when **both** `CONFIG_SCHEMA` and `configure` are present. `set_logger()` is called after `configure()`, always, if present.

---

## 3. CONFIG_SCHEMA — config injection

Declare `CONFIG_SCHEMA` to receive values from `[plugins.myplugin]` in `~/.config/swim/config.toml`.

```python
import logging

CONFIG_SCHEMA = {
    "port": {"type": int, "default": 9000, "description": "Service port"},
    "host": {"type": str, "default": "localhost", "description": "Service host"},
    "api_url": {"type": str, "description": "Base URL — required, no default"},
}

_port: int = 9000
_host: str = "localhost"
_api_url: str = ""


def configure(config: dict) -> None:
    global _port, _host, _api_url
    _port = config["port"]
    _host = config["host"]
    _api_url = config["api_url"]
```

The corresponding operator config in `~/.config/swim/config.toml`:

```toml
[plugins.myplugin]
port = 8080
host = "myserver"
api_url = "http://myserver:8080/api"
```

Rules enforced by the registry:

- `type` must be a Python type: `int`, `str`, `float`, or `bool`. The registry casts and validates each user-supplied value against the declared type.
- Fields without `"default"` are **required**. If the operator has not supplied a value (or a `plugin.toml` `config_defaults` entry), the plugin fails to load with `PluginConfigError`.
- Unknown keys in the operator's config raise `PluginConfigError` — the registry does not silently ignore extra keys.
- `configure()` receives the fully-merged `dict` with all keys present and correctly typed. You do not need to call `dict.get()` with fallbacks inside `configure()`.

The inference plugin (`swim_server/plugins/examples/inference_plugin.py`) is a production example of `CONFIG_SCHEMA` + `configure()`.

---

## 4. set_logger() — structured logging

```python
import logging

_log: logging.Logger | None = None


def set_logger(logger: logging.Logger) -> None:
    global _log
    _log = logger


def _do_work() -> None:
    _log and _log.info("Work started")
    _log and _log.warning("Unexpected condition: %s", "detail")
    _log and _log.error("Failure: %s", "reason")
```

The injected logger is named `swim_plugins.<name>` (e.g. `swim_plugins.myplugin`). It participates in the standard Python `logging` hierarchy, so operators can configure it with any `logging` handler.

The `_log and _log.info(...)` idiom is safe when the plugin is imported outside of a swims daemon (for example, during unit tests) where `set_logger()` has not been called.

---

## 5. health_check() — health status

```python
import urllib.request
import json
from swim_server.plugins.base import HealthCheckResult, HealthStatus


def health_check() -> HealthCheckResult:
    try:
        with urllib.request.urlopen("http://localhost:9000/ping", timeout=2) as resp:
            data = json.loads(resp.read())
        queue_depth = data.get("queue", 0)
        status = HealthStatus.DEGRADED if queue_depth > 100 else HealthStatus.HEALTHY
        return HealthCheckResult(
            status=status,
            message=f"Service up, queue={queue_depth}",
            metrics={"queue_depth": queue_depth, "response_ms": 42},
        )
    except Exception as exc:
        return HealthCheckResult(
            status=HealthStatus.UNHEALTHY,
            message=f"Service unreachable: {exc}",
        )
```

`HealthStatus` values:

| Value | Meaning |
|---|---|
| `HEALTHY` | Service operating normally |
| `DEGRADED` | Service up but impaired (high load, partial failure) |
| `UNHEALTHY` | Service down or not responding |
| `TIMEOUT` | Set by the registry when health_check() exceeds the timeout |
| `ERROR` | Set by the registry when health_check() raises an unhandled exception |

`metrics` is a `dict[str, Any]`. Use it for numeric values that operators want to see in `swim health --verbose` or `GET /health?verbose=true`. Keep values JSON-serializable (numbers, strings, lists, dicts).

The default health check timeout is 5 seconds. All plugin health checks run in parallel, so total health check wall time equals the slowest plugin, not the sum of all plugins.

---

## 6. COMMANDS dict

Each key in `COMMANDS` is the command name (must match `^[a-zA-Z][a-zA-Z0-9_-]*$`). The value is a definition dict:

```python
from swim_server.plugins.base import CommandResult


def _run_job(mode: str, count: int) -> CommandResult:
    results = [f"run-{i}" for i in range(count)]
    return CommandResult(
        success=True,
        message=f"Ran {count} iterations in {mode!r} mode",
        data={"results": results},
    )


COMMANDS = {
    "run": {
        "description": "Run a job",
        "arguments": [
            {
                "name": "mode",
                "type": "enum",
                "choices": ["fast", "slow"],
                "required": True,
                "description": "Execution mode",
            },
            {
                "name": "count",
                "type": "int",
                "required": False,
                "default": 1,
                "description": "Number of iterations",
            },
        ],
        "execute": _run_job,
        "timeout_override": 60.0,
    }
}
```

Definition dict keys:

| Key | Type | Required | Description |
|---|---|---|---|
| `"description"` | `str` | Yes | Shown in `swim exec --help` and schema cache |
| `"arguments"` | `list[dict]` | No | List of argument descriptors (see below) |
| `"execute"` | `Callable` | Yes | The function that runs the command |
| `"timeout_override"` | `float` | No | Per-command timeout in seconds; overrides the global 30 s default |

Argument descriptor keys:

| Key | Type | Required | Description |
|---|---|---|---|
| `"name"` | `str` | Yes | Argument name passed as a keyword argument to `execute` |
| `"type"` | `str` | Yes | `"string"`, `"int"`, `"float"`, `"bool"`, or `"enum"` |
| `"required"` | `bool` | No | Defaults to `True` |
| `"default"` | `Any` | No | Used when argument is absent and `required=False` |
| `"description"` | `str` | No | Human-readable description |
| `"choices"` | `list[str]` | For enum | Valid values for `"enum"` type |

The registry validates all arguments before calling `execute`. If validation fails, the command returns `CommandResult(success=False, ...)` without calling `execute`.

---

## 7. Cooperative cancellation

For commands that run longer than a few seconds, accept `_cancel: threading.Event | None = None`. The registry detects this parameter via `inspect.signature` and sets the event when the command times out.

```python
import threading
import time
from swim_server.plugins.base import CommandResult


def _long_job(iterations: int, _cancel: threading.Event | None = None) -> CommandResult:
    for i in range(iterations):
        if _cancel is not None and _cancel.is_set():
            return CommandResult(
                success=False,
                message=f"Cancelled after {i} of {iterations} iterations",
                exit_code=130,
            )
        # Do one unit of work
        time.sleep(1)

    return CommandResult(
        success=True,
        message=f"Completed {iterations} iterations",
    )
```

After setting the event, the registry waits up to 2 additional seconds for the thread to exit cleanly before abandoning it. This gives cooperative commands time to roll back state or close connections.

Check the event **before** a blocking call (sleep, HTTP request, subprocess), not after — this ensures cancellation is detected without waiting for the blocking call to return.

Use `exit_code=130` to signal clean cancellation (matching the shell convention for SIGINT-terminated processes). `exit_code=124` is reserved by the registry for hard timeouts (commands that did not accept `_cancel` or did not respond to it).

The inference plugin's `switch_model_command` is a production example: it checks `_cancel` each iteration of the polling loop and rolls back the config file before returning.

---

## 8. CommandResult patterns

```python
from swim_server.plugins.base import CommandResult

# Success with structured data
result_ok = CommandResult(
    success=True,
    message="Model switched to qwen3_80b",
    data={"previous": "llama3_8b", "current": "qwen3_80b", "elapsed_s": 12.4},
)

# Failure with non-zero exit code
result_fail = CommandResult(
    success=False,
    message="Service unreachable on port 9000",
    exit_code=1,
)

# Clean cancellation
result_cancel = CommandResult(
    success=False,
    message="Cancelled after 5 of 90 polling iterations",
    exit_code=130,
)
```

Exit code conventions:

| Code | Meaning |
|---|---|
| `0` | Success (default) |
| `1` | General failure |
| `124` | Timeout — set by the registry, not by the plugin |
| `130` | Cancelled (cooperative cancellation via `_cancel`) |

`data` is a `dict[str, Any]` serialized to JSON and returned to the caller. Keep keys short and values JSON-serializable: strings, ints, floats, bools, lists, and nested dicts. Do not put Python objects, exceptions, file handles, or callables in `data`.

`message` is a human-readable single-line summary. It is always displayed to the operator. Detailed information belongs in `data`.

`duration_ms` is set automatically by the registry — do not set it in your plugin.

---

## 9. Testing without real dependencies

Write plugin code as a string inside the test and load it through `PluginRegistry`. This avoids any file-system coupling and lets you mock external services inside the plugin string.

```python
import textwrap
import pytest
from swim_server.plugins.registry import PluginRegistry


@pytest.fixture
def plugin_dir(tmp_path):
    (tmp_path / "myplugin.py").write_text(textwrap.dedent("""\
        from swim_server.plugins.base import CommandResult, HealthCheckResult, HealthStatus

        PLUGIN_META = {"name": "myplugin", "version": "1.0.0", "description": "test plugin"}

        def health_check() -> HealthCheckResult:
            return HealthCheckResult(status=HealthStatus.HEALTHY, message="ok")

        def _greet(name: str) -> CommandResult:
            return CommandResult(success=True, message=f"Hello, {name}!")

        COMMANDS = {
            "greet": {
                "description": "Greet someone",
                "arguments": [
                    {"name": "name", "type": "string", "required": True, "description": "name"},
                ],
                "execute": _greet,
            }
        }
    """))
    return tmp_path


def test_greet_command(plugin_dir):
    registry = PluginRegistry(plugin_dir=plugin_dir, plugins_config={})
    registry.reload_all()
    result = registry.execute_command("myplugin", "greet", {"name": "World"})
    assert result.success is True
    assert "World" in result.message


def test_health_check(plugin_dir):
    registry = PluginRegistry(plugin_dir=plugin_dir, plugins_config={})
    registry.reload_all()
    plugin = registry.get("myplugin")
    assert plugin is not None
    result = registry.run_health_check(plugin)
    assert result.status.value == "healthy"
```

To test config injection, pass `plugins_config={"myplugin": {"port": 1234}}` to `PluginRegistry` and verify that `configure()` was called with the merged values.

To mock external services (HTTP endpoints, subprocess calls, file reads), inject the mock into the plugin string using `unittest.mock.patch` applied to the module path `swim_plugins.myplugin.<function>`.

---

## 10. Deployment

The recommended workflow uses `swim plugin` subcommands (swims 0.3.0+):

```bash
# Upload plugin file (and sidecar .toml if present) then trigger reload
swim plugin install myplugin.py strix-halo

# List all loaded plugins and their status
swim plugin list strix-halo

# Check plugin health summaries
swim plugin status strix-halo

# Send SIGHUP to the daemon (reload all plugins from disk)
swim plugin reload strix-halo

# Remove a plugin from the server and reload
swim plugin remove myplugin strix-halo
```

Manual fallback when `swim plugin` is unavailable or swims is not running:

```bash
# Copy the plugin file directly via scp
# NOTE: <swims-host> is a placeholder. The address this example used to carry,
# 192.168.88.56 (strix-halo), was wiped on 2026-07-25 and no host runs swims
# there now — see the operator manual (AGENTS.md) § "Live Homelab Servers".
scp myplugin.py user@<swims-host>:~/.config/swim/plugins/

# Optionally copy a sidecar manifest
scp myplugin.toml user@<swims-host>:~/.config/swim/plugins/

# Hot-reload the running daemon (no restart needed)
ssh user@<swims-host> 'kill -HUP $(cat /tmp/swims.pid)'

# Cache plugin schemas locally for tab completion
swim update strix-halo
```

---

## 11. plugin.toml manifest

A sidecar `myplugin.toml` placed alongside `myplugin.py` (in the same directory) provides package-level metadata and config defaults.

```toml
[plugin]
name        = "myplugin"
version     = "1.0.0"
author      = "Your Name"
description = "Does something useful on the remote server"
min_swims   = "0.3.0"

[plugin.config_defaults]
port = 9000
host = "localhost"
```

Fields:

| Field | Type | Description |
|---|---|---|
| `name` | string | Must match `PLUGIN_META["name"]` in the `.py` file |
| `version` | string | Plugin version (semver) |
| `author` | string | Author name |
| `description` | string | Short description |
| `min_swims` | string | Minimum swims version required (not enforced yet, informational) |
| `config_defaults` | table | Default values for `CONFIG_SCHEMA` fields |

`config_defaults` are merged **under** operator config: if the operator has set `port = 8080` in their `config.toml`, that value wins over `config_defaults.port = 9000`. The merge order is: `CONFIG_SCHEMA` defaults → `plugin.toml` config_defaults → operator `config.toml` values.

`swim plugin install` uploads both the `.py` and the `.toml` (if present) in a single SFTP session.

---

## 12. Common mistakes

**1. Mutating module-level state inside execute functions without a lock**
Module state persists across calls within a single daemon run. If two commands run concurrently (the registry uses a thread pool), unsynchronized writes to module globals produce race conditions. Use `threading.Lock` around any mutable shared state, or keep state local to the execute function.

**2. Blocking in health_check()**
Health checks time out after 5 seconds and run in parallel with other plugins. A blocking `health_check()` (e.g. a slow HTTP call with a 30 s timeout) will return `HealthStatus.TIMEOUT` and degrade the overall `/health` response. Use short HTTP timeouts (2–3 s) and return `UNHEALTHY` on connection failure rather than waiting.

**3. Not handling cancellation in long-running commands**
A command that does not accept `_cancel` will block its thread until it finishes or the hard timeout fires. The thread is then abandoned — it keeps running in the background and holds any resources (file locks, network connections) it opened. Accept `_cancel` in any command that loops or waits longer than a few seconds, and check it at the top of each iteration.

**4. Returning non-serializable values in data**
`CommandResult.data` is serialized to JSON before being sent to the client. Putting Python objects (e.g., `Path`, `datetime`, `subprocess.CompletedProcess`), exceptions, or file handles in `data` causes a serialization error at response time, not at command time. Convert to strings, ints, or dicts before returning.

**5. Hardcoding paths and ports**
Hardcoded paths break when the plugin is deployed to a server with a different layout. Declare all host-specific values in `CONFIG_SCHEMA` with sensible `default` values, and read them from the `configure(config)` argument. The inference plugin demonstrates this for `llama_port` and `model_conf`.

**6. Catching all exceptions silently**
`except Exception: pass` inside an execute function hides errors from the operator. Return `CommandResult(success=False, message=str(exc), exit_code=1)` instead. The registry wraps unhandled exceptions itself and returns a failure result, but silent catches prevent it from doing so.

**7. Missing required PLUGIN_META keys**
`name`, `version`, and `description` are all required. A plugin missing any one fails to load with `PluginValidationError` and appears in `registry.load_errors`. The daemon logs the error and continues loading other plugins — the broken plugin is simply absent.

**8. Using print() instead of the injected logger**
`print()` writes to the daemon's stdout (captured by `nohup` if started that way) without any timestamp or level. Use `set_logger()` + `_log.info()` / `_log.warning()` for events that operators need to see in structured logs. Reserve `print()` for debugging only, and remove it before deploying.
