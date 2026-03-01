"""Tests for plugin system core functionality.

Tests plugin health check execution, timeout handling, and error isolation.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from swim_server.plugins.base import HealthStatus
from swim_server.plugins.registry import PluginRegistry


@pytest.fixture
def temp_plugin_dir() -> Path:
    """Create a temporary plugin directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


class TestPluginHealthCheck:
    """Tests for plugin health check execution."""

    def test_health_check_execution_with_timeout(self, temp_plugin_dir: Path) -> None:
        """Test plugin health_check() execution with timeout (T024)."""
        # Create a slow plugin
        plugin_file = temp_plugin_dir / "slow_plugin.py"
        plugin_file.write_text('''"""A slow plugin."""
import time
from swim_server.plugins.base import HealthCheckResult, HealthStatus

PLUGIN_META = {
    "name": "slow_plugin",
    "version": "1.0.0",
    "description": "A slow plugin for timeout testing",
}

def health_check() -> HealthCheckResult:
    time.sleep(10)  # Sleep longer than timeout
    return HealthCheckResult(status=HealthStatus.HEALTHY, message="OK")
''')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir, plugin_timeout=0.5)
        registry.reload_all()

        plugin = registry.get("slow_plugin")
        assert plugin is not None

        result = registry.run_health_check(plugin, timeout=0.5)
        assert result.status == HealthStatus.TIMEOUT
        assert "timed out" in result.message.lower()

    def test_health_check_returns_result(self, temp_plugin_dir: Path) -> None:
        """Test health check returns proper result."""
        plugin_file = temp_plugin_dir / "healthy_plugin.py"
        plugin_file.write_text('''"""A healthy plugin."""
from swim_server.plugins.base import HealthCheckResult, HealthStatus

PLUGIN_META = {
    "name": "healthy_plugin",
    "version": "1.0.0",
    "description": "A healthy plugin",
}

def health_check() -> HealthCheckResult:
    return HealthCheckResult(
        status=HealthStatus.HEALTHY,
        message="All good",
        metrics={"connections": 10},
    )
''')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        registry.reload_all()

        plugin = registry.get("healthy_plugin")
        result = registry.run_health_check(plugin)

        assert result.status == HealthStatus.HEALTHY
        assert result.message == "All good"
        assert result.metrics == {"connections": 10}
        assert result.duration_ms > 0

    def test_failing_plugin_isolation(self, temp_plugin_dir: Path) -> None:
        """Test failing plugin isolation (T025)."""
        # Create a plugin that raises an exception
        failing_plugin = temp_plugin_dir / "failing_plugin.py"
        failing_plugin.write_text('''"""A failing plugin."""
from swim_server.plugins.base import HealthCheckResult, HealthStatus

PLUGIN_META = {
    "name": "failing_plugin",
    "version": "1.0.0",
    "description": "A plugin that fails",
}

def health_check() -> HealthCheckResult:
    raise RuntimeError("Plugin crash!")
''')

        # Create a healthy plugin
        healthy_plugin = temp_plugin_dir / "healthy_plugin.py"
        healthy_plugin.write_text('''"""A healthy plugin."""
from swim_server.plugins.base import HealthCheckResult, HealthStatus

PLUGIN_META = {
    "name": "healthy_plugin",
    "version": "1.0.0",
    "description": "A healthy plugin",
}

def health_check() -> HealthCheckResult:
    return HealthCheckResult(status=HealthStatus.HEALTHY, message="OK")
''')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        registry.reload_all()

        # Both plugins should be loaded
        assert "failing_plugin" in registry.plugins
        assert "healthy_plugin" in registry.plugins

        # Failing plugin should return error status
        failing = registry.get("failing_plugin")
        result = registry.run_health_check(failing)
        assert result.status == HealthStatus.ERROR
        assert "crash" in result.message.lower() or "error" in result.message.lower()

        # Healthy plugin should still work
        healthy = registry.get("healthy_plugin")
        result = registry.run_health_check(healthy)
        assert result.status == HealthStatus.HEALTHY

    def test_no_health_check_returns_healthy(self, temp_plugin_dir: Path) -> None:
        """Test plugin without health_check returns healthy."""
        plugin_file = temp_plugin_dir / "no_health.py"
        plugin_file.write_text('''"""Plugin without health check."""

PLUGIN_META = {
    "name": "no_health",
    "version": "1.0.0",
    "description": "No health check defined",
}
''')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        registry.reload_all()

        plugin = registry.get("no_health")
        result = registry.run_health_check(plugin)
        assert result.status == HealthStatus.HEALTHY
        assert "no health check" in result.message.lower()


class TestPluginCommands:
    """Tests for plugin command functionality."""

    def test_plugin_command_registration(self, temp_plugin_dir: Path) -> None:
        """Test plugin command registration from COMMANDS dict (T055)."""
        plugin_file = temp_plugin_dir / "command_plugin.py"
        plugin_file.write_text('''"""Plugin with commands."""
from swim_server.plugins.base import CommandResult

PLUGIN_META = {
    "name": "command_plugin",
    "version": "1.0.0",
    "description": "A plugin with commands",
}

def greet(name: str = "World") -> CommandResult:
    return CommandResult(success=True, message=f"Hello, {name}!")

COMMANDS = {
    "greet": {
        "description": "Greet someone",
        "arguments": [
            {"name": "name", "type": "string", "required": False, "default": "World"}
        ],
        "execute": greet,
    },
}
''')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        registry.reload_all()

        plugin = registry.get("command_plugin")
        assert plugin is not None
        assert "greet" in plugin.commands
        assert plugin.commands["greet"].description == "Greet someone"

    def test_command_argument_validation(self, temp_plugin_dir: Path) -> None:
        """Test command argument validation (T058)."""
        plugin_file = temp_plugin_dir / "cmd_plugin.py"
        plugin_file.write_text('''"""Plugin with typed command."""
from swim_server.plugins.base import CommandResult

PLUGIN_META = {
    "name": "cmd_plugin",
    "version": "1.0.0",
    "description": "Plugin with typed command",
}

def add(a: int, b: int) -> CommandResult:
    return CommandResult(success=True, message=str(a + b))

COMMANDS = {
    "add": {
        "description": "Add two numbers",
        "arguments": [
            {"name": "a", "type": "int", "required": True},
            {"name": "b", "type": "int", "required": True},
        ],
        "execute": add,
    },
}
''')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        registry.reload_all()

        # Missing required argument
        result = registry.execute_command("cmd_plugin", "add", {"a": 1})
        assert not result.success
        assert "missing" in result.message.lower() or "required" in result.message.lower()

        # Wrong type
        result = registry.execute_command("cmd_plugin", "add", {"a": "not-a-number", "b": 2})
        assert not result.success
        assert "int" in result.message.lower() or "type" in result.message.lower()

    def test_command_timeout_handling(self, temp_plugin_dir: Path) -> None:
        """Test command timeout handling (T059)."""
        plugin_file = temp_plugin_dir / "slow_cmd.py"
        plugin_file.write_text('''"""Plugin with slow command."""
import time
from swim_server.plugins.base import CommandResult

PLUGIN_META = {
    "name": "slow_cmd",
    "version": "1.0.0",
    "description": "Plugin with slow command",
}

def slow() -> CommandResult:
    time.sleep(10)
    return CommandResult(success=True, message="Done")

COMMANDS = {
    "slow": {
        "description": "A slow command",
        "execute": slow,
    },
}
''')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir, command_timeout=0.5)
        registry.reload_all()

        result = registry.execute_command("slow_cmd", "slow", {}, timeout=0.5)
        assert not result.success
        assert "timed out" in result.message.lower()

    def test_command_execution_success(self, temp_plugin_dir: Path) -> None:
        """Test successful command execution."""
        plugin_file = temp_plugin_dir / "echo_plugin.py"
        plugin_file.write_text('''"""Echo plugin."""
from swim_server.plugins.base import CommandResult

PLUGIN_META = {
    "name": "echo_plugin",
    "version": "1.0.0",
    "description": "Echo plugin",
}

def echo(msg: str = "hello") -> CommandResult:
    return CommandResult(success=True, message=f"Echo: {msg}", data={"echoed": msg})

COMMANDS = {
    "echo": {
        "description": "Echo a message",
        "arguments": [
            {"name": "msg", "type": "string", "required": False, "default": "hello"}
        ],
        "execute": echo,
    },
}
''')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        registry.reload_all()

        result = registry.execute_command("echo_plugin", "echo", {"msg": "test"})
        assert result.success
        assert "Echo: test" in result.message
        assert result.data == {"echoed": "test"}
        assert result.duration_ms > 0


class TestBuiltinPlugins:
    """Tests for built-in plugin base classes (Phase 8)."""

    def test_http_health_check_base_class(self) -> None:
        """Test HTTPHealthCheck base class (T086)."""
        from swim_server.plugins.builtin import HTTPHealthCheck

        # Create a simple HTTP check
        check = HTTPHealthCheck(
            url="http://localhost:9999/nonexistent",
            name="test_http",
            version="1.0.0",
            description="Test HTTP check",
            timeout=1.0,
        )

        # Should return unhealthy (connection refused)
        result = check.health_check()
        assert result.status in (HealthStatus.UNHEALTHY, HealthStatus.ERROR)

        # Verify plugin meta
        meta = check.get_plugin_meta()
        assert meta["name"] == "test_http"
        assert meta["version"] == "1.0.0"

    def test_http_health_check_no_url(self) -> None:
        """Test HTTPHealthCheck without URL returns error."""
        from swim_server.plugins.builtin import HTTPHealthCheck

        check = HTTPHealthCheck()
        result = check.health_check()
        assert result.status == HealthStatus.ERROR
        assert "No URL" in result.message

    def test_tcp_health_check_base_class(self) -> None:
        """Test TCPHealthCheck base class (T087)."""
        from swim_server.plugins.builtin import TCPHealthCheck

        # Create a TCP check for a closed port
        check = TCPHealthCheck(
            host="localhost",
            port=59999,  # Very unlikely to be open
            name="test_tcp",
            version="1.0.0",
            description="Test TCP check",
            timeout=1.0,
        )

        # Should return unhealthy (connection refused)
        result = check.health_check()
        assert result.status == HealthStatus.UNHEALTHY
        assert result.metrics is not None
        assert result.metrics["port"] == 59999

        # Verify plugin meta
        meta = check.get_plugin_meta()
        assert meta["name"] == "test_tcp"

    def test_tcp_health_check_no_port(self) -> None:
        """Test TCPHealthCheck without port returns error."""
        from swim_server.plugins.builtin import TCPHealthCheck

        check = TCPHealthCheck()
        result = check.health_check()
        assert result.status == HealthStatus.ERROR
        assert "No port" in result.message

    def test_process_health_check_base_class(self) -> None:
        """Test ProcessHealthCheck base class (T088)."""
        from swim_server.plugins.builtin import ProcessHealthCheck

        # Create a process check for python (should be running)
        check = ProcessHealthCheck(
            process_name="python",
            name="test_process",
            version="1.0.0",
            description="Test process check",
        )

        # Should return healthy (python is running these tests!)
        result = check.health_check()
        assert result.status == HealthStatus.HEALTHY
        assert result.metrics is not None
        assert result.metrics["process_count"] >= 1

        # Verify plugin meta
        meta = check.get_plugin_meta()
        assert meta["name"] == "test_process"

    def test_process_health_check_not_found(self) -> None:
        """Test ProcessHealthCheck for non-existent process."""
        from swim_server.plugins.builtin import ProcessHealthCheck

        # Check for a process that doesn't exist
        check = ProcessHealthCheck(
            process_name="this_process_definitely_does_not_exist_12345",
            name="test_not_found",
            version="1.0.0",
            description="Test not found",
        )

        result = check.health_check()
        assert result.status == HealthStatus.UNHEALTHY
        assert result.metrics is not None
        assert result.metrics["process_count"] == 0

    def test_process_health_check_no_name(self) -> None:
        """Test ProcessHealthCheck without process name returns error."""
        from swim_server.plugins.builtin import ProcessHealthCheck

        check = ProcessHealthCheck()
        result = check.health_check()
        assert result.status == HealthStatus.ERROR
        assert "No process" in result.message
