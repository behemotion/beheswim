"""Tests for swims HTTP API.

Tests API endpoints for health checks, plugin listing, and command execution.
"""

from __future__ import annotations

import json
import tempfile
import threading
import time
from collections.abc import Generator
from http.client import HTTPConnection
from pathlib import Path

import pytest

from swim_server.api.server import create_server
from swim_server.plugins.registry import PluginRegistry


@pytest.fixture
def temp_plugin_dir() -> Generator[Path]:
    """Create a temporary plugin directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def sample_plugin(temp_plugin_dir: Path) -> Path:
    """Create a sample plugin file."""
    plugin_file = temp_plugin_dir / "sample_plugin.py"
    plugin_file.write_text('''"""Sample plugin for API testing."""
from swim_server.plugins.base import HealthCheckResult, HealthStatus, CommandResult

PLUGIN_META = {
    "name": "sample",
    "version": "1.0.0",
    "description": "Sample plugin for testing",
}

def health_check() -> HealthCheckResult:
    return HealthCheckResult(
        status=HealthStatus.HEALTHY,
        message="Sample is healthy",
        metrics={"connections": 5},
        warnings=["Low memory warning"],
    )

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
    return plugin_file


@pytest.fixture
def server_with_plugin(temp_plugin_dir: Path, sample_plugin: Path) -> Generator[tuple[HTTPConnection, int]]:
    """Start a test server with sample plugin loaded."""
    registry = PluginRegistry(plugin_dir=temp_plugin_dir)
    registry.reload_all()

    # Find a free port
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        port = s.getsockname()[1]

    server = create_server("127.0.0.1", port, registry)

    # Start server in background thread
    server_thread = threading.Thread(target=server.serve_forever)
    server_thread.daemon = True
    server_thread.start()

    # Wait for server to be ready
    time.sleep(0.1)

    conn = HTTPConnection("127.0.0.1", port, timeout=5)

    yield conn, port

    # Cleanup
    server.shutdown()
    registry.shutdown()
    conn.close()


class TestHealthEndpoint:
    """Tests for GET /health endpoint."""

    def test_health_endpoint_returns_basic_response(
        self, server_with_plugin: tuple[HTTPConnection, int]
    ) -> None:
        """Test /health endpoint returns basic response (T033)."""
        conn, port = server_with_plugin

        conn.request("GET", "/health")
        response = conn.getresponse()

        assert response.status == 200

        data = json.loads(response.read())
        assert "status" in data
        assert "message" in data
        assert "timestamp" in data
        assert data["status"] == "healthy"

    def test_health_reports_plugin_load_errors(
        self, temp_plugin_dir: Path
    ) -> None:
        """A plugin that fails to load must not be reported as healthy."""
        broken_plugin = temp_plugin_dir / "broken.py"
        broken_plugin.write_text('''"""Plugin with a manifest/code version mismatch."""
PLUGIN_META = {
    "name": "broken",
    "version": "2.3.0",
    "description": "Deliberately mismatched for the test",
}
''')
        manifest = temp_plugin_dir / "broken.toml"
        manifest.write_text('''[plugin]
name = "broken"
version = "2.2.0"
description = "Stale manifest version"
''')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir, require_manifest=True)
        registry.reload_all()
        assert registry.load_errors, "fixture setup should produce a load error"

        import socket

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("", 0))
            port = s.getsockname()[1]

        from swim_server.api.server import create_server

        server = create_server("127.0.0.1", port, registry)
        server_thread = threading.Thread(target=server.serve_forever)
        server_thread.daemon = True
        server_thread.start()
        time.sleep(0.1)

        conn = HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            conn.request("GET", "/health")
            response = conn.getresponse()
            data = json.loads(response.read())
        finally:
            conn.close()
            server.shutdown()
            registry.shutdown()

        assert data["status"] == "unhealthy"
        assert "load_errors" in data
        assert data["load_errors"][0]["file"].endswith("broken.py")
        assert "version" in data["load_errors"][0]["error"]

    def test_health_verbose_includes_plugin_details(
        self, server_with_plugin: tuple[HTTPConnection, int]
    ) -> None:
        """Test /health?verbose=true includes plugin details (T034)."""
        conn, port = server_with_plugin

        conn.request("GET", "/health?verbose=true")
        response = conn.getresponse()

        assert response.status == 200

        data = json.loads(response.read())
        assert "plugins" in data
        assert len(data["plugins"]) > 0

        plugin = data["plugins"][0]
        assert "name" in plugin
        assert "version" in plugin
        assert "status" in plugin
        assert plugin["name"] == "sample"
        assert plugin["version"] == "1.0.0"

    def test_verbose_response_includes_timing(
        self, server_with_plugin: tuple[HTTPConnection, int]
    ) -> None:
        """Test verbose response includes timing per plugin (T035)."""
        conn, port = server_with_plugin

        conn.request("GET", "/health?verbose=true")
        response = conn.getresponse()

        data = json.loads(response.read())
        assert "plugins" in data

        plugin = data["plugins"][0]
        assert "duration_ms" in plugin
        assert plugin["duration_ms"] >= 0

    def test_verbose_includes_system_metrics(
        self, server_with_plugin: tuple[HTTPConnection, int]
    ) -> None:
        """Test verbose response includes system metrics."""
        conn, port = server_with_plugin

        conn.request("GET", "/health?verbose=true")
        response = conn.getresponse()

        data = json.loads(response.read())
        assert "system" in data

        system = data["system"]
        assert "hostname" in system
        assert "cpu" in system
        assert "memory" in system

    def test_verbose_includes_warnings(
        self, server_with_plugin: tuple[HTTPConnection, int]
    ) -> None:
        """Test verbose response includes warnings."""
        conn, port = server_with_plugin

        conn.request("GET", "/health?verbose=true")
        response = conn.getresponse()

        data = json.loads(response.read())
        plugin = data["plugins"][0]

        assert "warnings" in plugin
        assert "Low memory warning" in plugin["warnings"]


class TestPluginsEndpoint:
    """Tests for plugin-related endpoints."""

    def test_list_plugins(
        self, server_with_plugin: tuple[HTTPConnection, int]
    ) -> None:
        """Test GET /plugins lists all plugins."""
        conn, port = server_with_plugin

        conn.request("GET", "/plugins")
        response = conn.getresponse()

        assert response.status == 200

        data = json.loads(response.read())
        assert "plugins" in data
        assert len(data["plugins"]) == 1

        plugin = data["plugins"][0]
        assert plugin["name"] == "sample"
        assert plugin["has_health_check"] is True

    def test_get_plugin_details(
        self, server_with_plugin: tuple[HTTPConnection, int]
    ) -> None:
        """Test GET /plugins/{name} returns plugin details."""
        conn, port = server_with_plugin

        conn.request("GET", "/plugins/sample")
        response = conn.getresponse()

        assert response.status == 200

        data = json.loads(response.read())
        assert "meta" in data
        assert data["meta"]["name"] == "sample"
        assert "commands" in data

    def test_get_nonexistent_plugin(
        self, server_with_plugin: tuple[HTTPConnection, int]
    ) -> None:
        """Test GET /plugins/{name} returns 404 for unknown plugin."""
        conn, port = server_with_plugin

        conn.request("GET", "/plugins/nonexistent")
        response = conn.getresponse()

        assert response.status == 404


class TestCommandsEndpoint:
    """Tests for command-related endpoints."""

    def test_list_all_commands(
        self, server_with_plugin: tuple[HTTPConnection, int]
    ) -> None:
        """Test /commands endpoint lists all commands (T057)."""
        conn, port = server_with_plugin

        conn.request("GET", "/commands")
        response = conn.getresponse()

        assert response.status == 200

        data = json.loads(response.read())
        assert "commands" in data
        assert len(data["commands"]) == 1

        cmd = data["commands"][0]
        assert cmd["plugin"] == "sample"
        assert cmd["command"] == "greet"

    def test_execute_command(
        self, server_with_plugin: tuple[HTTPConnection, int]
    ) -> None:
        """Test /execute endpoint executes command (T056)."""
        conn, port = server_with_plugin

        body = json.dumps({
            "plugin": "sample",
            "command": "greet",
            "args": {"name": "Test"}
        })

        conn.request("POST", "/execute", body, {"Content-Type": "application/json"})
        response = conn.getresponse()

        assert response.status == 200

        data = json.loads(response.read())
        assert data["success"] is True
        assert "Hello, Test!" in data["message"]

    def test_execute_nonexistent_plugin(
        self, server_with_plugin: tuple[HTTPConnection, int]
    ) -> None:
        """Test /execute returns 404 for unknown plugin."""
        conn, port = server_with_plugin

        body = json.dumps({
            "plugin": "nonexistent",
            "command": "test",
        })

        conn.request("POST", "/execute", body, {"Content-Type": "application/json"})
        response = conn.getresponse()

        assert response.status == 404

    def test_execute_missing_required_field(
        self, server_with_plugin: tuple[HTTPConnection, int]
    ) -> None:
        """Test /execute returns 400 for missing fields."""
        conn, port = server_with_plugin

        body = json.dumps({"plugin": "sample"})  # Missing command

        conn.request("POST", "/execute", body, {"Content-Type": "application/json"})
        response = conn.getresponse()

        assert response.status == 400


class TestReloadEndpoint:
    """Tests for reload endpoint."""

    def test_reload_plugins(
        self, server_with_plugin: tuple[HTTPConnection, int]
    ) -> None:
        """Test POST /reload reloads plugins."""
        conn, port = server_with_plugin

        conn.request("POST", "/reload")
        response = conn.getresponse()

        assert response.status == 200

        data = json.loads(response.read())
        assert "success" in data
        assert "loaded_count" in data
