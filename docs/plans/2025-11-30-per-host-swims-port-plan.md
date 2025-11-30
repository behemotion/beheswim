# Per-Host Swims Port Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Enable per-server swims port configuration so swim client connects to correct daemon port on each remote host.

**Architecture:** Add `swims_port` field to `Server` dataclass. Commands resolve port before creating `SwimsClient`. Config command extended to support `servers.<alias>.swims_port` paths. SSH-based port verification on connection failures.

**Tech Stack:** Python 3.13+, dataclasses, Click CLI, TOML config

---

## Task 1: Add swims_port Field to Server Dataclass

**Files:**
- Modify: `swim/core/config.py:29-38`
- Test: `tests/unit/test_config.py`

**Step 1: Write failing test for swims_port field**

Add to `tests/unit/test_config.py`:

```python
class TestServerSwimsPort:
    """Tests for Server.swims_port field."""

    def test_server_swims_port_defaults_to_none(self) -> None:
        """swims_port should default to None."""
        server = Server(
            alias="web-01",
            address="192.168.1.10",
            user="admin",
        )
        assert server.swims_port is None

    def test_server_with_custom_swims_port(self) -> None:
        """Server should support custom swims_port."""
        server = Server(
            alias="web-01",
            address="192.168.1.10",
            user="admin",
            swims_port=9000,
        )
        assert server.swims_port == 9000
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_config.py::TestServerSwimsPort -v`
Expected: FAIL with "TypeError: Server.__init__() got an unexpected keyword argument 'swims_port'"

**Step 3: Implement swims_port field**

In `swim/core/config.py`, update Server dataclass (lines 29-38):

```python
@dataclass
class Server:
    """A server configuration entry."""

    alias: str
    address: str
    user: str
    port: int = DEFAULT_PORT
    ssh_key: str | None = None
    swims_port: int | None = None  # Swims daemon port (None = use global default)
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_config.py::TestServerSwimsPort -v`
Expected: PASS

**Step 5: Commit**

```bash
git add swim/core/config.py tests/unit/test_config.py
git commit -m "feat(config): add swims_port field to Server dataclass"
```

---

## Task 2: Update Config Parsing for swims_port

**Files:**
- Modify: `swim/core/config.py:228-235`
- Test: `tests/unit/test_config.py`

**Step 1: Write failing test for parsing swims_port from TOML**

Add to `tests/unit/test_config.py`:

```python
class TestConfigSwimsPortParsing:
    """Tests for swims_port parsing."""

    def test_load_config_with_swims_port(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Should parse swims_port from config file."""
        config_file = tmp_path / "config.toml"
        config_file.write_text('''
[settings]
default_project = "hosts"

[settings.swims]
port = 8018

[projects.hosts.servers.web-01]
address = "192.168.1.10"
port = 22
user = "admin"
swims_port = 9000
''')
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        config = load_config()
        server = config.projects["hosts"].servers["web-01"]

        assert server.swims_port == 9000

    def test_load_config_without_swims_port(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """swims_port should default to None when not in config."""
        config_file = tmp_path / "config.toml"
        config_file.write_text('''
[settings]
default_project = "hosts"

[settings.swims]
port = 8018

[projects.hosts.servers.web-01]
address = "192.168.1.10"
port = 22
user = "admin"
''')
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        config = load_config()
        server = config.projects["hosts"].servers["web-01"]

        assert server.swims_port is None
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_config.py::TestConfigSwimsPortParsing -v`
Expected: FAIL with "AssertionError: assert None == 9000"

**Step 3: Update _parse_config to handle swims_port**

In `swim/core/config.py`, update the server parsing (around line 229-235):

```python
        for alias, server_data in servers_data.items():
            servers[alias] = Server(
                alias=alias,
                address=server_data.get("address", ""),
                user=server_data.get("user", ""),
                port=server_data.get("port", DEFAULT_PORT),
                ssh_key=server_data.get("ssh_key"),
                swims_port=server_data.get("swims_port"),
            )
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_config.py::TestConfigSwimsPortParsing -v`
Expected: PASS

**Step 5: Commit**

```bash
git add swim/core/config.py tests/unit/test_config.py
git commit -m "feat(config): parse swims_port from TOML config"
```

---

## Task 3: Update Config Serialization for swims_port

**Files:**
- Modify: `swim/core/config.py:355-362`
- Test: `tests/unit/test_config.py`

**Step 1: Write failing test for serializing swims_port**

Add to `tests/unit/test_config.py`:

```python
class TestConfigSwimsPortSerialization:
    """Tests for swims_port serialization."""

    def test_save_and_load_roundtrip_with_swims_port(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """swims_port should survive save/load roundtrip."""
        config_file = tmp_path / "config.toml"
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        original = Config(
            default_project="hosts",
            projects={
                "hosts": Project(
                    name="hosts",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="10.0.1.5",
                            user="admin",
                            swims_port=9000,
                        )
                    },
                )
            },
        )

        save_config(original)
        loaded = load_config()

        server = loaded.projects["hosts"].servers["web-01"]
        assert server.swims_port == 9000

    def test_swims_port_none_not_serialized(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """swims_port=None should not appear in TOML."""
        config_file = tmp_path / "config.toml"
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        config = Config(
            default_project="hosts",
            projects={
                "hosts": Project(
                    name="hosts",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="10.0.1.5",
                            user="admin",
                            swims_port=None,
                        )
                    },
                )
            },
        )

        save_config(config)
        content = config_file.read_text()

        assert "swims_port" not in content
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_config.py::TestConfigSwimsPortSerialization -v`
Expected: FAIL with "AssertionError: assert None == 9000" (first test) or similar

**Step 3: Update _serialize_config to handle swims_port**

In `swim/core/config.py`, update the server serialization (around lines 355-362):

```python
        for alias, server in sorted(project.servers.items()):
            lines.append(f"[projects.{project_name}.servers.{alias}]")
            lines.append(f'address = "{server.address}"')
            lines.append(f"port = {server.port}")
            lines.append(f'user = "{server.user}"')
            if server.ssh_key:
                lines.append(f'ssh_key = "{server.ssh_key}"')
            if server.swims_port is not None:
                lines.append(f"swims_port = {server.swims_port}")
            lines.append("")
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_config.py::TestConfigSwimsPortSerialization -v`
Expected: PASS

**Step 5: Commit**

```bash
git add swim/core/config.py tests/unit/test_config.py
git commit -m "feat(config): serialize swims_port to TOML config"
```

---

## Task 4: Add Port Resolution Helper Function

**Files:**
- Modify: `swim/core/config.py`
- Test: `tests/unit/test_config.py`

**Step 1: Write failing test for port resolution**

Add to `tests/unit/test_config.py`:

```python
from swim.core.config import resolve_swims_port, DEFAULT_SWIMS_PORT


class TestResolveSwimsPort:
    """Tests for resolve_swims_port helper."""

    def test_returns_server_swims_port_when_set(self) -> None:
        """Should return server.swims_port when explicitly set."""
        server = Server(alias="web-01", address="10.0.0.1", user="admin", swims_port=9000)
        config = Config()

        port = resolve_swims_port(server, config)

        assert port == 9000

    def test_returns_global_port_when_server_port_none(self) -> None:
        """Should return global swims.port when server.swims_port is None."""
        server = Server(alias="web-01", address="10.0.0.1", user="admin", swims_port=None)
        config = Config()
        config.settings.swims.port = 8500

        port = resolve_swims_port(server, config)

        assert port == 8500

    def test_returns_default_when_both_default(self) -> None:
        """Should return DEFAULT_SWIMS_PORT as fallback."""
        server = Server(alias="web-01", address="10.0.0.1", user="admin")
        config = Config()

        port = resolve_swims_port(server, config)

        assert port == DEFAULT_SWIMS_PORT
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_config.py::TestResolveSwimsPort -v`
Expected: FAIL with "ImportError: cannot import name 'resolve_swims_port'"

**Step 3: Implement resolve_swims_port function**

Add to `swim/core/config.py` after the Server dataclass:

```python
def resolve_swims_port(server: Server, config: Config) -> int:
    """Resolve the swims port for a server.

    Priority: server.swims_port -> config.settings.swims.port -> DEFAULT_SWIMS_PORT

    Args:
        server: The server to resolve port for.
        config: The configuration.

    Returns:
        The resolved swims port.
    """
    if server.swims_port is not None:
        return server.swims_port
    return config.settings.swims.port
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_config.py::TestResolveSwimsPort -v`
Expected: PASS

**Step 5: Commit**

```bash
git add swim/core/config.py tests/unit/test_config.py
git commit -m "feat(config): add resolve_swims_port helper function"
```

---

## Task 5: Simplify SwimsClient Constructor

**Files:**
- Modify: `swim/core/swims_client.py:23-38`
- Test: `tests/unit/test_swims_client.py` (new file)

**Step 1: Write failing test for simplified SwimsClient**

Create `tests/unit/test_swims_client.py`:

```python
"""Unit tests for SwimsClient."""

from __future__ import annotations

import pytest

from swim.core.swims_client import SwimsClient


class TestSwimsClientInit:
    """Tests for SwimsClient initialization."""

    def test_requires_explicit_port(self) -> None:
        """SwimsClient should use provided port."""
        client = SwimsClient(host="192.168.1.10", port=9000)

        assert client.port == 9000
        assert client.base_url == "http://192.168.1.10:9000"

    def test_defaults_port_to_8018(self) -> None:
        """SwimsClient should default to 8018 when port not provided."""
        client = SwimsClient(host="192.168.1.10")

        assert client.port == 8018
        assert client.base_url == "http://192.168.1.10:8018"

    def test_localhost_default(self) -> None:
        """SwimsClient should default host to localhost."""
        client = SwimsClient()

        assert client.host == "localhost"
        assert client.port == 8018
```

**Step 2: Run test to verify current behavior**

Run: `pytest tests/unit/test_swims_client.py -v`
Expected: May pass partially (current implementation auto-resolves from config)

**Step 3: Simplify SwimsClient to not auto-resolve**

Update `swim/core/swims_client.py`:

```python
@dataclass
class SwimsClient:
    """HTTP client for swims server API."""

    host: str = "localhost"
    port: int = 8018  # Explicit port, no auto-resolution
    timeout: float = 10.0

    @property
    def base_url(self) -> str:
        """Get the base URL for the swims API."""
        return f"http://{self.host}:{self.port}"
```

Remove the `__post_init__` method entirely.

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_swims_client.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add swim/core/swims_client.py tests/unit/test_swims_client.py
git commit -m "refactor(swims_client): simplify to require explicit port"
```

---

## Task 6: Update Execute Command to Resolve Port

**Files:**
- Modify: `swim/commands/execute.py:89-116`
- Test: `tests/unit/test_execute_command.py`

**Step 1: Write failing test for port resolution in execute**

Add to `tests/unit/test_execute_command.py`:

```python
class TestExecutePortResolution:
    """Tests for port resolution in execute command."""

    def test_uses_server_swims_port(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Execute should use server.swims_port when set."""
        config_file = tmp_path / "config.toml"
        config_file.write_text('''
[settings]
default_project = "hosts"

[settings.swims]
port = 8018

[projects.hosts.servers.web-01]
address = "192.168.1.10"
port = 22
user = "admin"
swims_port = 9000
''')
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        # Mock SwimsClient to capture what port was used
        captured_port = None

        class MockSwimsClient:
            def __init__(self, host: str, port: int):
                nonlocal captured_port
                captured_port = port

            def execute_command(self, plugin: str, command: str, args: dict):
                return {"success": True, "message": "ok"}

        monkeypatch.setattr("swim.commands.execute.SwimsClient", MockSwimsClient)

        from click.testing import CliRunner
        from swim.commands.execute import execute_cmd

        runner = CliRunner()
        result = runner.invoke(execute_cmd, ["web-01", "hello:greet"])

        assert captured_port == 9000
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_execute_command.py::TestExecutePortResolution -v`
Expected: FAIL with "assert None == 9000" or similar

**Step 3: Update execute command to resolve port**

In `swim/commands/execute.py`, update around line 116:

```python
from swim.core.config import load_config, resolve_swims_port
# ... existing imports ...

@click.command("exec", context_settings={"ignore_unknown_options": True, "allow_extra_args": True})
@click.argument("target")
@click.argument("command")
@click.argument("args", nargs=-1, type=click.UNPROCESSED)
def execute_cmd(target: str, command: str, args: tuple[str, ...]) -> None:
    # ... existing code until line 98 ...

    project, server = result

    # ... existing plugin:command parsing ...

    # Resolve swims port
    swims_port = resolve_swims_port(server, config)

    # Execute command
    client = SwimsClient(host=server.address, port=swims_port)
    # ... rest of function ...
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_execute_command.py::TestExecutePortResolution -v`
Expected: PASS

**Step 5: Commit**

```bash
git add swim/commands/execute.py tests/unit/test_execute_command.py
git commit -m "feat(execute): resolve swims_port per server"
```

---

## Task 7: Update Health Command to Resolve Port

**Files:**
- Modify: `swim/commands/health.py:389-395`
- Test: `tests/unit/test_health_command.py` (create if needed)

**Step 1: Write failing test for port resolution in health**

Create or update `tests/unit/test_health_command.py`:

```python
"""Unit tests for health command."""

from __future__ import annotations

from pathlib import Path

import pytest


class TestHealthPortResolution:
    """Tests for port resolution in health command."""

    def test_uses_server_swims_port_for_verbose(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Health --verbose should use server.swims_port when set."""
        config_file = tmp_path / "config.toml"
        config_file.write_text('''
[settings]
default_project = "hosts"

[settings.swims]
port = 8018

[projects.hosts.servers.web-01]
address = "192.168.1.10"
port = 22
user = "admin"
swims_port = 9000
''')
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        # Mock the health check and SwimsClient
        captured_port = None

        class MockSwimsClient:
            def __init__(self, host: str, port: int):
                nonlocal captured_port
                captured_port = port

            def get_health(self, verbose: bool = False):
                return {"status": "healthy", "message": "ok"}

        monkeypatch.setattr("swim.commands.health.SwimsClient", MockSwimsClient)

        # Mock check_health to avoid network calls
        from swim.core.health import HealthResult, HealthStatus
        monkeypatch.setattr(
            "swim.commands.health.check_health",
            lambda **kwargs: HealthResult(status=HealthStatus.HEALTHY),
        )

        from click.testing import CliRunner
        from swim.commands.health import health_cmd

        runner = CliRunner()
        result = runner.invoke(health_cmd, ["--verbose", "web-01"])

        assert captured_port == 9000
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_health_command.py::TestHealthPortResolution -v`
Expected: FAIL

**Step 3: Update health command to resolve port**

In `swim/commands/health.py`, around lines 389-395:

```python
from swim.core.config import Config, Project, Server, load_config, resolve_swims_port
# ... existing code ...

# In health_cmd function, around line 395:
                if server_result:
                    _, server = server_result
                    swims_port = resolve_swims_port(server, config)
                    client = SwimsClient(host=server.address, port=swims_port)
                    health_data = client.get_health(verbose=True)
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_health_command.py::TestHealthPortResolution -v`
Expected: PASS

**Step 5: Commit**

```bash
git add swim/commands/health.py tests/unit/test_health_command.py
git commit -m "feat(health): resolve swims_port per server"
```

---

## Task 8: Extend Config Command for Server Properties

**Files:**
- Modify: `swim/commands/config.py`
- Test: `tests/unit/test_config_command.py`

**Step 1: Write failing tests for server property access**

Add to `tests/unit/test_config_command.py`:

```python
class TestConfigServerProperties:
    """Tests for server property access via config command."""

    def test_get_server_swims_port(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Should get server.swims_port via config get."""
        config_file = tmp_path / "config.toml"
        config_file.write_text('''
[settings]
default_project = "hosts"

[settings.swims]
port = 8018

[projects.hosts.servers.web-01]
address = "192.168.1.10"
port = 22
user = "admin"
swims_port = 9000
''')
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        from click.testing import CliRunner
        from swim.commands.config import config_cmd

        runner = CliRunner()
        result = runner.invoke(config_cmd, ["get", "servers.web-01.swims_port"])

        assert result.exit_code == 0
        assert "9000" in result.output

    def test_set_server_swims_port(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Should set server.swims_port via config set."""
        config_file = tmp_path / "config.toml"
        config_file.write_text('''
[settings]
default_project = "hosts"

[settings.swims]
port = 8018

[projects.hosts.servers.web-01]
address = "192.168.1.10"
port = 22
user = "admin"
''')
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        from click.testing import CliRunner
        from swim.commands.config import config_cmd

        runner = CliRunner()
        result = runner.invoke(config_cmd, ["set", "servers.web-01.swims_port", "9000"])

        assert result.exit_code == 0

        # Verify it was saved
        from swim.core.config import load_config
        config = load_config()
        assert config.projects["hosts"].servers["web-01"].swims_port == 9000

    def test_get_server_not_found(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Should error when server not found."""
        config_file = tmp_path / "config.toml"
        config_file.write_text('''
[settings]
default_project = "hosts"

[settings.swims]
port = 8018

[projects.hosts]
''')
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        from click.testing import CliRunner
        from swim.commands.config import config_cmd

        runner = CliRunner()
        result = runner.invoke(config_cmd, ["get", "servers.nonexistent.swims_port"])

        assert result.exit_code == 1
        assert "not found" in result.output.lower()
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_config_command.py::TestConfigServerProperties -v`
Expected: FAIL with KeyError or similar

**Step 3: Extend get_setting_value for server properties**

In `swim/commands/config.py`, update `get_setting_value` function:

```python
def get_setting_value(config: Config, key: str) -> Any:
    """Get a setting value from config.

    Args:
        config: The configuration.
        key: The setting key (e.g., "swims.port" or "servers.web-01.swims_port").

    Returns:
        The setting value.

    Raises:
        KeyError: If key is not a valid setting.
    """
    parts = key.split(".", 1)
    if len(parts) < 2:
        raise KeyError(f"Invalid key format: {key}")

    section, rest = parts

    if section == "swims":
        # Global swims settings
        swims = config.settings.swims
        if rest == "port":
            return swims.port
        elif rest == "plugin_timeout":
            return swims.plugin_timeout
        elif rest == "command_timeout":
            return swims.command_timeout
        elif rest == "plugin_dir":
            return swims.plugin_dir
        else:
            raise KeyError(f"Unknown setting: {key}")

    elif section == "servers":
        # Server-specific settings: servers.<alias>.<property>
        server_parts = rest.split(".", 1)
        if len(server_parts) != 2:
            raise KeyError(f"Invalid server key format: {key}. Use servers.<alias>.<property>")

        alias, prop = server_parts

        # Find server in any project
        server = None
        for project in config.projects.values():
            if alias in project.servers:
                server = project.servers[alias]
                break

        if server is None:
            raise KeyError(f"Server not found: {alias}")

        if prop == "swims_port":
            return server.swims_port if server.swims_port is not None else f"(default: {config.settings.swims.port})"
        elif prop == "port":
            return server.port
        elif prop == "address":
            return server.address
        elif prop == "user":
            return server.user
        else:
            raise KeyError(f"Unknown server property: {prop}")

    else:
        raise KeyError(f"Unknown section: {section}")
```

**Step 4: Extend set_setting_value for server properties**

In `swim/commands/config.py`, update `set_setting_value` function:

```python
# Add to SETTINGS_SCHEMA at the top:
SERVER_PROPERTIES_SCHEMA: dict[str, dict[str, Any]] = {
    "swims_port": {
        "type": int,
        "validate": lambda v: 1 <= v <= 65535,
        "validate_error": "Port must be between 1 and 65535",
    },
    "port": {
        "type": int,
        "validate": lambda v: 1 <= v <= 65535,
        "validate_error": "Port must be between 1 and 65535",
    },
}


def set_setting_value(config: Config, key: str, value: Any) -> None:
    """Set a setting value in config.

    Args:
        config: The configuration to modify.
        key: The setting key.
        value: The value to set.

    Raises:
        KeyError: If key is not a valid setting.
        ValueError: If value is invalid.
    """
    parts = key.split(".", 1)
    if len(parts) < 2:
        raise KeyError(f"Invalid key format: {key}")

    section, rest = parts

    if section == "swims":
        # Existing global settings logic
        schema = SETTINGS_SCHEMA.get(key)
        if schema is None:
            raise KeyError(f"Unknown setting: {key}")

        # Type conversion
        try:
            typed_value = schema["type"](value)
        except (ValueError, TypeError) as e:
            raise ValueError(f"Invalid value for {key}: {e}") from e

        # Custom validation
        if "validate" in schema and not schema["validate"](typed_value):
            raise ValueError(schema.get("validate_error", f"Invalid value for {key}"))

        # Warn about privileged ports
        if key == "swims.port" and typed_value < 1024:
            warning(f"Port {typed_value} requires root privileges")

        # Set the value
        if rest == "port":
            config.settings.swims.port = typed_value
        elif rest == "plugin_timeout":
            config.settings.swims.plugin_timeout = typed_value
        elif rest == "command_timeout":
            config.settings.swims.command_timeout = typed_value
        elif rest == "plugin_dir":
            config.settings.swims.plugin_dir = typed_value

    elif section == "servers":
        # Server-specific settings
        server_parts = rest.split(".", 1)
        if len(server_parts) != 2:
            raise KeyError(f"Invalid server key format: {key}. Use servers.<alias>.<property>")

        alias, prop = server_parts

        # Find server in any project
        server = None
        for project in config.projects.values():
            if alias in project.servers:
                server = project.servers[alias]
                break

        if server is None:
            raise KeyError(f"Server not found: {alias}")

        # Validate property
        schema = SERVER_PROPERTIES_SCHEMA.get(prop)
        if schema is None:
            raise KeyError(f"Cannot set server property: {prop}")

        # Type conversion
        try:
            typed_value = schema["type"](value)
        except (ValueError, TypeError) as e:
            raise ValueError(f"Invalid value for {key}: {e}") from e

        # Custom validation
        if "validate" in schema and not schema["validate"](typed_value):
            raise ValueError(schema.get("validate_error", f"Invalid value for {key}"))

        # Warn about privileged ports
        if prop in ("port", "swims_port") and typed_value < 1024:
            warning(f"Port {typed_value} requires root privileges")

        # Set the value
        if prop == "swims_port":
            server.swims_port = typed_value
        elif prop == "port":
            server.port = typed_value

    else:
        raise KeyError(f"Unknown section: {section}")
```

**Step 5: Run test to verify it passes**

Run: `pytest tests/unit/test_config_command.py::TestConfigServerProperties -v`
Expected: PASS

**Step 6: Commit**

```bash
git add swim/commands/config.py tests/unit/test_config_command.py
git commit -m "feat(config): extend config command for server properties"
```

---

## Task 9: Add --swims-port Flag to Add Command

**Files:**
- Modify: `swim/commands/add.py:226-317`
- Test: `tests/unit/test_add_command.py` (create if needed)

**Step 1: Write failing test for --swims-port flag**

Create `tests/unit/test_add_command.py`:

```python
"""Unit tests for add command."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest


class TestAddSwimsPort:
    """Tests for --swims-port flag in add command."""

    def test_add_with_swims_port(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Add command should accept --swims-port flag."""
        config_file = tmp_path / "config.toml"
        config_file.write_text('''
[settings]
default_project = "hosts"

[settings.swims]
port = 8018

[projects.hosts]
''')
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        # Mock prompts and SSH test
        with patch("swim.commands.add.prompt_address", return_value="192.168.1.10"), \
             patch("swim.commands.add.prompt_port", return_value=22), \
             patch("swim.commands.add.prompt_username", return_value="admin"), \
             patch("swim.commands.add.prompt_password", return_value="secret"), \
             patch("swim.commands.add.validate_server") as mock_validate, \
             patch("swim.commands.add.test_ssh_connection", return_value=True):

            mock_validate.return_value.ping_ok = True
            mock_validate.return_value.port_ok = True

            from click.testing import CliRunner
            from swim.commands.add import add

            runner = CliRunner()
            result = runner.invoke(add, ["web-01", "--swims-port", "9000"])

            assert result.exit_code == 0

            from swim.core.config import load_config
            config = load_config()
            assert config.projects["hosts"].servers["web-01"].swims_port == 9000
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_add_command.py::TestAddSwimsPort -v`
Expected: FAIL with "Error: No such option: --swims-port"

**Step 3: Add --swims-port flag to add command**

In `swim/commands/add.py`, update the command and `add_server_to_config`:

```python
def add_server_to_config(
    config: Config,
    project_name: str,
    alias: str,
    address: str,
    port: int,
    user: str,
    swims_port: int | None = None,
) -> None:
    """Add a server to the configuration.

    Args:
        config: The configuration.
        project_name: The project to add the server to.
        alias: The server alias.
        address: The server address.
        port: The SSH port.
        user: The default username.
        swims_port: The swims daemon port (optional).
    """
    # Ensure project exists
    if project_name not in config.projects:
        config.projects[project_name] = Project(name=project_name)

    project = config.projects[project_name]

    # Add server
    project.servers[alias] = Server(
        alias=alias,
        address=address,
        port=port,
        user=user,
        swims_port=swims_port,
    )

    save_config(config)


@click.command("add")
@click.argument("alias")
@click.option("-p", "--project", default=None, help="Project to add server to")
@click.option("--swims-port", type=int, default=None, help="Swims daemon port on this server")
@click.pass_context
def add(ctx: click.Context, alias: str, project: str | None, swims_port: int | None) -> None:
    """Add a new server to Swim.

    ALIAS is the name for the server (e.g., web-01, db-server).

    Use -p/--project to specify a project, otherwise uses default project.
    Use --swims-port to specify a custom swims daemon port.

    If ALIAS is in format user@server, adds credentials for an existing server.
    """
    # ... existing code until line 311 ...

    # Save to config (update the call)
    add_server_to_config(config, project_name, alias, address, port, user, swims_port)

    # ... rest of function ...
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_add_command.py::TestAddSwimsPort -v`
Expected: PASS

**Step 5: Commit**

```bash
git add swim/commands/add.py tests/unit/test_add_command.py
git commit -m "feat(add): add --swims-port flag"
```

---

## Task 10: Update List Command to Show swims_port

**Files:**
- Modify: `swim/commands/list.py:63-69,132-138`
- Test: `tests/unit/test_list_command.py` (create if needed)

**Step 1: Write failing test for swims_port display**

Create `tests/unit/test_list_command.py`:

```python
"""Unit tests for list command."""

from __future__ import annotations

from io import StringIO

import pytest

from swim.core.config import Config, Project, Server


class TestListSwimsPort:
    """Tests for swims_port display in list command."""

    def test_tree_shows_swims_port_when_set(self) -> None:
        """Tree view should show swims_port when set."""
        from swim.commands.list import format_tree

        config = Config(
            default_project="hosts",
            projects={
                "hosts": Project(
                    name="hosts",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="192.168.1.10",
                            user="admin",
                            swims_port=9000,
                        )
                    },
                )
            },
        )

        output = StringIO()
        format_tree(config, output)
        result = output.getvalue()

        assert "swims 9000" in result or "swims:9000" in result

    def test_tree_hides_swims_port_when_default(self) -> None:
        """Tree view should not show swims_port when using default."""
        from swim.commands.list import format_tree

        config = Config(
            default_project="hosts",
            projects={
                "hosts": Project(
                    name="hosts",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="192.168.1.10",
                            user="admin",
                            swims_port=None,
                        )
                    },
                )
            },
        )

        output = StringIO()
        format_tree(config, output)
        result = output.getvalue()

        assert "swims" not in result.lower()
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_list_command.py::TestListSwimsPort -v`
Expected: FAIL with "AssertionError: assert 'swims 9000' in ..."

**Step 3: Update format_tree to show swims_port**

In `swim/commands/list.py`, update lines 63-69:

```python
        for alias, server in sorted(project.servers.items()):
            port_info = f":{server.port}" if server.port != 22 else ""
            swims_info = f" swims:{server.swims_port}" if server.swims_port else ""
            server_label = (
                f"[green]{alias}[/green] "
                f"[dim]{server.user}@{server.address}{port_info}{swims_info}[/dim]"
            )
            project_node.add(server_label)
```

Also update `format_servers_table` (lines 126-138) and `format_all_servers_table`:

```python
def format_servers_table(project: Project, output: TextIO | None = None) -> None:
    # ... existing setup ...

    table = Table(title=f"Servers in '{project.name}'")
    table.add_column("Alias", style="green")
    table.add_column("Address")
    table.add_column("Port", justify="right")
    table.add_column("Swims Port", justify="right")
    table.add_column("User")

    for alias, server in sorted(project.servers.items()):
        swims_port_str = str(server.swims_port) if server.swims_port else "(default)"
        table.add_row(
            alias,
            server.address,
            str(server.port),
            swims_port_str,
            server.user,
        )
    # ...


def format_all_servers_table(config: Config, output: TextIO | None = None) -> None:
    # ... existing setup ...

    table = Table(title="All Servers")
    table.add_column("Project", style="cyan")
    table.add_column("Alias", style="green")
    table.add_column("Address")
    table.add_column("Port", justify="right")
    table.add_column("Swims Port", justify="right")
    table.add_column("User")

    for project_name, project in sorted(config.projects.items()):
        for alias, server in sorted(project.servers.items()):
            swims_port_str = str(server.swims_port) if server.swims_port else "(default)"
            table.add_row(
                project_name,
                alias,
                server.address,
                str(server.port),
                swims_port_str,
                server.user,
            )
    # ...
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_list_command.py::TestListSwimsPort -v`
Expected: PASS

**Step 5: Commit**

```bash
git add swim/commands/list.py tests/unit/test_list_command.py
git commit -m "feat(list): display swims_port in server listings"
```

---

## Task 11: Add SSH-Based Port Verification

**Files:**
- Create: `swim/core/port_verification.py`
- Test: `tests/unit/test_port_verification.py`

**Step 1: Write failing tests for port verification**

Create `tests/unit/test_port_verification.py`:

```python
"""Unit tests for port verification."""

from __future__ import annotations

import pytest

from swim.core.port_verification import PortVerificationResult, verify_swims_port


class TestVerifySwimsPort:
    """Tests for verify_swims_port function."""

    def test_returns_match_when_ports_equal(self) -> None:
        """Should indicate match when client and server ports are equal."""
        result = PortVerificationResult(
            client_port=9000,
            server_port=9000,
            verified=True,
        )

        assert result.ports_match is True

    def test_returns_mismatch_when_ports_differ(self) -> None:
        """Should indicate mismatch when ports differ."""
        result = PortVerificationResult(
            client_port=9000,
            server_port=8018,
            verified=True,
        )

        assert result.ports_match is False

    def test_returns_not_verified_on_ssh_failure(self) -> None:
        """Should indicate not verified when SSH fails."""
        result = PortVerificationResult(
            client_port=9000,
            server_port=None,
            verified=False,
            error="SSH connection failed",
        )

        assert result.verified is False
        assert result.ports_match is None
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_port_verification.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Implement port verification module**

Create `swim/core/port_verification.py`:

```python
"""SSH-based port verification for swims daemon.

Verifies that client-configured swims port matches server configuration.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from swim.core.ssh import SSHConnection


@dataclass
class PortVerificationResult:
    """Result of port verification."""

    client_port: int
    server_port: int | None
    verified: bool
    error: str | None = None

    @property
    def ports_match(self) -> bool | None:
        """Check if ports match. None if verification failed."""
        if not self.verified or self.server_port is None:
            return None
        return self.client_port == self.server_port


def read_remote_swims_port(
    host: str,
    ssh_port: int,
    user: str,
    password: str | None = None,
    key_path: str | None = None,
) -> int | None:
    """Read swims port from remote server's config.

    Args:
        host: Server address.
        ssh_port: SSH port.
        user: SSH username.
        password: SSH password.
        key_path: Path to SSH key.

    Returns:
        The configured swims port, or None if unable to read.
    """
    conn = SSHConnection(
        host=host,
        port=ssh_port,
        user=user,
        password=password,
        key_path=key_path,
    )

    try:
        with conn:
            # Read the config file
            result = conn.run("cat ~/.config/swim/config.toml 2>/dev/null || echo ''")
            if not result.stdout:
                return 8018  # Default if no config

            # Parse swims.port from TOML
            import tomllib
            try:
                config_data = tomllib.loads(result.stdout)
                return config_data.get("settings", {}).get("swims", {}).get("port", 8018)
            except Exception:
                return 8018  # Default on parse error
    except Exception:
        return None


def verify_swims_port(
    host: str,
    ssh_port: int,
    user: str,
    client_port: int,
    password: str | None = None,
    key_path: str | None = None,
) -> PortVerificationResult:
    """Verify swims port matches between client config and server.

    Args:
        host: Server address.
        ssh_port: SSH port.
        user: SSH username.
        client_port: Port configured on client.
        password: SSH password.
        key_path: Path to SSH key.

    Returns:
        PortVerificationResult with comparison details.
    """
    try:
        server_port = read_remote_swims_port(host, ssh_port, user, password, key_path)
        if server_port is None:
            return PortVerificationResult(
                client_port=client_port,
                server_port=None,
                verified=False,
                error="Could not read server configuration via SSH",
            )

        return PortVerificationResult(
            client_port=client_port,
            server_port=server_port,
            verified=True,
        )
    except Exception as e:
        return PortVerificationResult(
            client_port=client_port,
            server_port=None,
            verified=False,
            error=str(e),
        )
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_port_verification.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add swim/core/port_verification.py tests/unit/test_port_verification.py
git commit -m "feat(core): add SSH-based port verification"
```

---

## Task 12: Integrate Port Verification in Connection Errors

**Files:**
- Modify: `swim/core/swims_client.py`
- Test: `tests/unit/test_swims_client.py`

**Step 1: Write failing test for enhanced error messages**

Add to `tests/unit/test_swims_client.py`:

```python
class TestSwimsClientErrorMessages:
    """Tests for enhanced error messages with port verification."""

    def test_connection_error_includes_port_mismatch_info(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Connection error should include port mismatch when detected."""
        from swim.core.port_verification import PortVerificationResult
        from swim.core.swims_client import SwimsClientError, diagnose_connection_error

        # Mock verification result
        verification = PortVerificationResult(
            client_port=9000,
            server_port=8018,
            verified=True,
        )

        message = diagnose_connection_error(
            host="192.168.1.10",
            port=9000,
            verification=verification,
        )

        assert "mismatch" in message.lower()
        assert "9000" in message
        assert "8018" in message

    def test_connection_error_service_not_running(self) -> None:
        """Connection error should indicate service not running when ports match."""
        from swim.core.port_verification import PortVerificationResult
        from swim.core.swims_client import diagnose_connection_error

        verification = PortVerificationResult(
            client_port=9000,
            server_port=9000,
            verified=True,
        )

        message = diagnose_connection_error(
            host="192.168.1.10",
            port=9000,
            verification=verification,
        )

        assert "not running" in message.lower()
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_swims_client.py::TestSwimsClientErrorMessages -v`
Expected: FAIL with "ImportError: cannot import name 'diagnose_connection_error'"

**Step 3: Add diagnose_connection_error function**

Add to `swim/core/swims_client.py`:

```python
from swim.core.port_verification import PortVerificationResult


def diagnose_connection_error(
    host: str,
    port: int,
    verification: PortVerificationResult | None = None,
) -> str:
    """Generate helpful error message for connection failures.

    Args:
        host: Server address.
        port: Port that failed.
        verification: Optional port verification result.

    Returns:
        Formatted error message.
    """
    if verification is None or not verification.verified:
        return f"Cannot connect to swims on {host}:{port}\nUnable to verify server config via SSH."

    if verification.ports_match:
        return (
            f"swims service not running on {host}\n"
            f"The server is configured for port {port}, but the service is not responding.\n"
            f"Run 'swims start' on the server to start the daemon."
        )
    else:
        return (
            f"Port mismatch on {host}\n"
            f"  Client configured: {verification.client_port}\n"
            f"  Server configured: {verification.server_port}\n"
            f"Update your config: swim config set servers.<alias>.swims_port {verification.server_port}"
        )
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_swims_client.py::TestSwimsClientErrorMessages -v`
Expected: PASS

**Step 5: Commit**

```bash
git add swim/core/swims_client.py tests/unit/test_swims_client.py
git commit -m "feat(swims_client): add diagnose_connection_error for better errors"
```

---

## Task 13: Run Full Test Suite and Fix Issues

**Files:**
- All modified files

**Step 1: Run full test suite**

Run: `pytest -v`
Expected: All tests pass

**Step 2: Run linting**

Run: `ruff check .`
Expected: No errors

**Step 3: Test CLI manually**

```bash
# Reinstall
uv tool install --force "/Users/alexandr/Repository/PROJECTS/swim[server]"

# Test commands
swim --version
swim config list
swim config set servers.test.swims_port 9000  # Should error if no server 'test'
```

**Step 4: Commit any fixes**

```bash
git add -A
git commit -m "fix: address test suite and linting issues"
```

---

## Task 14: Final Integration Test

**Files:**
- Test: `tests/integration/test_swims_port_integration.py`

**Step 1: Write integration test**

Create `tests/integration/test_swims_port_integration.py`:

```python
"""Integration tests for per-host swims port feature."""

from __future__ import annotations

from pathlib import Path

import pytest


class TestSwimsPortIntegration:
    """Integration tests for swims_port configuration flow."""

    def test_full_flow_add_list_config(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test complete flow: add server with swims_port, list, config get/set."""
        config_file = tmp_path / "config.toml"
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        from swim.core.config import Config, Project, Server, save_config, load_config

        # Create initial config
        config = Config(
            default_project="hosts",
            projects={
                "hosts": Project(
                    name="hosts",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="10.0.0.1",
                            user="admin",
                            swims_port=9000,
                        )
                    },
                )
            },
        )
        save_config(config)

        # Reload and verify
        loaded = load_config()
        assert loaded.projects["hosts"].servers["web-01"].swims_port == 9000

        # Test config get
        from click.testing import CliRunner
        from swim.commands.config import config_cmd

        runner = CliRunner()
        result = runner.invoke(config_cmd, ["get", "servers.web-01.swims_port"])
        assert result.exit_code == 0
        assert "9000" in result.output

        # Test config set
        result = runner.invoke(config_cmd, ["set", "servers.web-01.swims_port", "9500"])
        assert result.exit_code == 0

        # Verify change persisted
        loaded = load_config()
        assert loaded.projects["hosts"].servers["web-01"].swims_port == 9500
```

**Step 2: Run integration test**

Run: `pytest tests/integration/test_swims_port_integration.py -v`
Expected: PASS

**Step 3: Commit**

```bash
git add tests/integration/test_swims_port_integration.py
git commit -m "test: add integration tests for swims_port feature"
```

---

## Summary

This plan implements per-host swims port configuration in 14 tasks:

1. Add `swims_port` field to `Server` dataclass
2. Update config parsing for `swims_port`
3. Update config serialization for `swims_port`
4. Add `resolve_swims_port` helper function
5. Simplify `SwimsClient` constructor
6. Update `execute` command for port resolution
7. Update `health` command for port resolution
8. Extend `config` command for server properties
9. Add `--swims-port` flag to `add` command
10. Update `list` command to show `swims_port`
11. Add SSH-based port verification
12. Integrate port verification in error messages
13. Run full test suite and fix issues
14. Final integration test

Each task follows TDD: write failing test, implement, verify, commit.
