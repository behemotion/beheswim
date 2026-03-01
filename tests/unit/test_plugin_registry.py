"""Tests for PluginRegistry.

Tests plugin discovery, loading, validation, and hot-reload.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from swim_server.plugins.base import HealthStatus
from swim_server.plugins.registry import (
    PluginRegistry,
    PluginValidationError,
)


@pytest.fixture
def temp_plugin_dir() -> Path:
    """Create a temporary plugin directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def valid_plugin_content() -> str:
    """Valid plugin Python content."""
    return '''"""A valid test plugin."""

from swim_server.plugins.base import HealthCheckResult, HealthStatus

PLUGIN_META = {
    "name": "test_plugin",
    "version": "1.0.0",
    "description": "A test plugin",
}

def health_check() -> HealthCheckResult:
    return HealthCheckResult(
        status=HealthStatus.HEALTHY,
        message="Test plugin is healthy",
    )
'''


@pytest.fixture
def plugin_with_commands_content() -> str:
    """Plugin with commands."""
    return '''"""A plugin with commands."""

from swim_server.plugins.base import CommandResult

PLUGIN_META = {
    "name": "command_plugin",
    "version": "1.0.0",
    "description": "A plugin with commands",
}

def echo_command(message: str = "hello") -> CommandResult:
    return CommandResult(success=True, message=f"Echo: {message}")

COMMANDS = {
    "echo": {
        "description": "Echo a message",
        "arguments": [
            {"name": "message", "type": "string", "required": False, "default": "hello"}
        ],
        "execute": echo_command,
    },
}
'''


class TestPluginDiscovery:
    """Tests for plugin discovery functionality."""

    def test_discover_finds_py_files(self, temp_plugin_dir: Path, valid_plugin_content: str) -> None:
        """Test plugin discovery finds .py files (T021)."""
        # Create a plugin file
        plugin_file = temp_plugin_dir / "my_plugin.py"
        plugin_file.write_text(valid_plugin_content)

        # Create registry and discover
        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        discovered = registry.discover()

        assert len(discovered) == 1
        assert discovered[0] == plugin_file

    def test_discover_ignores_underscore_files(self, temp_plugin_dir: Path, valid_plugin_content: str) -> None:
        """Test discovery ignores files starting with underscore."""
        # Create files
        (temp_plugin_dir / "__init__.py").write_text("")
        (temp_plugin_dir / "_private.py").write_text(valid_plugin_content)
        (temp_plugin_dir / "public.py").write_text(valid_plugin_content)

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        discovered = registry.discover()

        assert len(discovered) == 1
        assert discovered[0].name == "public.py"

    def test_discover_empty_directory(self, temp_plugin_dir: Path) -> None:
        """Test discovery on empty directory."""
        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        discovered = registry.discover()
        assert discovered == []

    def test_discover_nonexistent_directory(self) -> None:
        """Test discovery on non-existent directory."""
        registry = PluginRegistry(plugin_dir=Path("/nonexistent/path"))
        discovered = registry.discover()
        assert discovered == []


class TestPluginLoading:
    """Tests for plugin loading functionality."""

    def test_loading_extracts_plugin_meta(self, temp_plugin_dir: Path, valid_plugin_content: str) -> None:
        """Test plugin loading extracts PLUGIN_META (T022)."""
        plugin_file = temp_plugin_dir / "test_plugin.py"
        plugin_file.write_text(valid_plugin_content)

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        plugin = registry.load(plugin_file)

        assert plugin.meta.name == "test_plugin"
        assert plugin.meta.version == "1.0.0"
        assert plugin.meta.description == "A test plugin"

    def test_loading_extracts_health_check(self, temp_plugin_dir: Path, valid_plugin_content: str) -> None:
        """Test loading extracts health_check function."""
        plugin_file = temp_plugin_dir / "test_plugin.py"
        plugin_file.write_text(valid_plugin_content)

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        plugin = registry.load(plugin_file)

        assert plugin.health_check is not None
        result = plugin.health_check()
        assert result.status == HealthStatus.HEALTHY

    def test_loading_extracts_commands(self, temp_plugin_dir: Path, plugin_with_commands_content: str) -> None:
        """Test loading extracts COMMANDS dict."""
        plugin_file = temp_plugin_dir / "command_plugin.py"
        plugin_file.write_text(plugin_with_commands_content)

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        plugin = registry.load(plugin_file)

        assert "echo" in plugin.commands
        assert plugin.commands["echo"].description == "Echo a message"

    def test_loading_duplicate_name_rejected(
        self, temp_plugin_dir: Path, valid_plugin_content: str
    ) -> None:
        """Test loading plugin with duplicate name is rejected."""
        plugin1 = temp_plugin_dir / "plugin1.py"
        plugin1.write_text(valid_plugin_content)

        plugin2 = temp_plugin_dir / "plugin2.py"
        plugin2.write_text(valid_plugin_content)  # Same PLUGIN_META name

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        registry.load(plugin1)

        with pytest.raises(PluginValidationError, match="already loaded"):
            registry.load(plugin2)


class TestPluginValidation:
    """Tests for plugin validation functionality."""

    def test_validation_rejects_missing_metadata(self, temp_plugin_dir: Path) -> None:
        """Test plugin validation rejects missing metadata (T023)."""
        plugin_file = temp_plugin_dir / "no_meta.py"
        plugin_file.write_text('"""No metadata."""\n')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        with pytest.raises(PluginValidationError, match="PLUGIN_META"):
            registry.load(plugin_file)

    def test_validation_rejects_missing_name(self, temp_plugin_dir: Path) -> None:
        """Test validation rejects missing name."""
        plugin_file = temp_plugin_dir / "no_name.py"
        plugin_file.write_text('''
PLUGIN_META = {
    "version": "1.0.0",
    "description": "Missing name",
}
''')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        with pytest.raises(PluginValidationError, match="name"):
            registry.load(plugin_file)

    def test_validation_rejects_invalid_name(self, temp_plugin_dir: Path) -> None:
        """Test validation rejects invalid name format."""
        plugin_file = temp_plugin_dir / "bad_name.py"
        plugin_file.write_text('''
PLUGIN_META = {
    "name": "123-invalid",
    "version": "1.0.0",
    "description": "Invalid name",
}
''')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        with pytest.raises(PluginValidationError, match="Invalid plugin name"):
            registry.load(plugin_file)

    def test_validation_rejects_missing_version(self, temp_plugin_dir: Path) -> None:
        """Test validation rejects missing version."""
        plugin_file = temp_plugin_dir / "no_version.py"
        plugin_file.write_text('''
PLUGIN_META = {
    "name": "test_plugin",
    "description": "Missing version",
}
''')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        with pytest.raises(PluginValidationError, match="version"):
            registry.load(plugin_file)

    def test_validation_rejects_invalid_version(self, temp_plugin_dir: Path) -> None:
        """Test validation rejects invalid version format."""
        plugin_file = temp_plugin_dir / "bad_version.py"
        plugin_file.write_text('''
PLUGIN_META = {
    "name": "test_plugin",
    "version": "not-a-version",
    "description": "Bad version",
}
''')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        with pytest.raises(PluginValidationError, match="Invalid version"):
            registry.load(plugin_file)

    def test_validation_rejects_missing_description(self, temp_plugin_dir: Path) -> None:
        """Test validation rejects missing description."""
        plugin_file = temp_plugin_dir / "no_desc.py"
        plugin_file.write_text('''
PLUGIN_META = {
    "name": "test_plugin",
    "version": "1.0.0",
}
''')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        with pytest.raises(PluginValidationError, match="description"):
            registry.load(plugin_file)


class TestPluginReload:
    """Tests for plugin reload functionality."""

    def test_reload_all_clears_and_reloads(
        self, temp_plugin_dir: Path, valid_plugin_content: str
    ) -> None:
        """Test reload_all clears existing plugins and reloads."""
        plugin_file = temp_plugin_dir / "test_plugin.py"
        plugin_file.write_text(valid_plugin_content)

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        registry.reload_all()

        assert "test_plugin" in registry.plugins
        assert registry.last_reload is not None

        # Reload again
        old_reload_time = registry.last_reload
        registry.reload_all()
        assert registry.last_reload > old_reload_time

    def test_reload_tracks_errors(self, temp_plugin_dir: Path) -> None:
        """Test reload tracks loading errors."""
        # Create invalid plugin
        bad_plugin = temp_plugin_dir / "bad.py"
        bad_plugin.write_text('"""Bad plugin."""\n')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        loaded, errors = registry.reload_all()

        assert loaded == 0
        assert errors == 1
        assert len(registry.load_errors) == 1

    def test_unload_removes_plugin(
        self, temp_plugin_dir: Path, valid_plugin_content: str
    ) -> None:
        """Test unload removes plugin from registry."""
        plugin_file = temp_plugin_dir / "test_plugin.py"
        plugin_file.write_text(valid_plugin_content)

        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        registry.load(plugin_file)

        assert "test_plugin" in registry.plugins

        result = registry.unload("test_plugin")
        assert result is True
        assert "test_plugin" not in registry.plugins

    def test_unload_nonexistent_returns_false(self, temp_plugin_dir: Path) -> None:
        """Test unload returns False for non-existent plugin."""
        registry = PluginRegistry(plugin_dir=temp_plugin_dir)
        result = registry.unload("nonexistent")
        assert result is False


def test_reload_rollback_on_total_failure(tmp_path):
    """If reload produces 0 plugins (all fail), previous plugins are restored."""
    import textwrap
    # Good plugin
    (tmp_path / "good.py").write_text(textwrap.dedent("""
        PLUGIN_META = {"name": "good", "version": "1.0.0", "description": "good plugin"}
    """))
    registry = PluginRegistry(plugin_dir=tmp_path)
    registry.reload_all()
    assert registry.get("good") is not None

    # Now overwrite with a broken plugin (syntax error)
    (tmp_path / "good.py").write_text("this is not valid python !!!")

    loaded, errors = registry.reload_all()
    assert errors == 1
    # Rollback: "good" should be back
    assert registry.get("good") is not None
