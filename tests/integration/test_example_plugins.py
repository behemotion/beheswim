"""Integration tests for example plugins.

Tests inference_plugin and hello_plugin functionality.
"""

from __future__ import annotations

import tempfile
from collections.abc import Generator
from pathlib import Path

import pytest

from swim_server.plugins.base import HealthStatus
from swim_server.plugins.registry import PluginRegistry


@pytest.fixture
def temp_plugin_dir() -> Generator[Path]:
    """Create a temporary plugin directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


class TestInferencePlugin:
    """Tests for inference plugin functionality."""

    def test_inference_plugin_loads_with_manifest(self, temp_plugin_dir: Path) -> None:
        """Test inference plugin loads correctly with manifest file."""
        # Copy plugin files
        plugin_py = Path("swim_server/plugins/examples/inference_plugin.py")
        plugin_toml = Path("swim_server/plugins/examples/inference_plugin.toml")

        if plugin_py.exists():
            (temp_plugin_dir / "inference.py").write_text(plugin_py.read_text())
        if plugin_toml.exists():
            (temp_plugin_dir / "inference.toml").write_text(plugin_toml.read_text())

        registry = PluginRegistry(plugin_dir=temp_plugin_dir, require_manifest=True)
        loaded, errors = registry.reload_all()

        if plugin_py.exists():
            assert loaded == 1
            assert "inference" in registry.plugins
            plugin = registry.get("inference")
            assert plugin is not None
            assert plugin.meta.name == "inference"
            assert plugin.meta.version == "2.3.0"
            assert "inference server management" in plugin.meta.description.lower()

    def test_inference_plugin_commands_exist(self, temp_plugin_dir: Path) -> None:
        """Test inference plugin has all expected commands."""
        plugin_py = Path("swim_server/plugins/examples/inference_plugin.py")
        plugin_toml = Path("swim_server/plugins/examples/inference_plugin.toml")

        if not (plugin_py.exists() and plugin_toml.exists()):
            pytest.skip("Example plugin files not found")

        (temp_plugin_dir / "inference.py").write_text(plugin_py.read_text())
        (temp_plugin_dir / "inference.toml").write_text(plugin_toml.read_text())

        registry = PluginRegistry(plugin_dir=temp_plugin_dir, require_manifest=True)
        registry.reload_all()

        plugin = registry.get("inference")
        assert plugin is not None

        expected_commands = [
            "status",
            "list_models",
            "switch",
            "sleep",
            "start",
            "gpu_memory",
        ]
        for cmd in expected_commands:
            assert cmd in plugin.commands, f"Command {cmd} not found"

    def test_inference_plugin_config_schema(self, temp_plugin_dir: Path) -> None:
        """Test inference plugin config schema is defined."""
        plugin_py = Path("swim_server/plugins/examples/inference_plugin.py")
        plugin_toml = Path("swim_server/plugins/examples/inference_plugin.toml")

        if not (plugin_py.exists() and plugin_toml.exists()):
            pytest.skip("Example plugin files not found")

        (temp_plugin_dir / "inference.py").write_text(plugin_py.read_text())
        (temp_plugin_dir / "inference.toml").write_text(plugin_toml.read_text())

        registry = PluginRegistry(
            plugin_dir=temp_plugin_dir,
            require_manifest=True,
            plugins_config={
                "inference": {
                    "llama_port": 9999,
                    "model_conf": "/tmp/test.conf",
                }
            },
        )
        registry.reload_all()

        plugin = registry.get("inference")
        assert plugin is not None
        assert plugin.config_schema is not None
        assert "llama_port" in plugin.config_schema
        assert "model_conf" in plugin.config_schema

    def test_inference_plugin_config_validation(self, temp_plugin_dir: Path) -> None:
        """Test inference plugin validates config values."""
        from swim_server.plugins.registry import PluginConfigError

        plugin_py = Path("swim_server/plugins/examples/inference_plugin.py")
        plugin_toml = Path("swim_server/plugins/examples/inference_plugin.toml")

        if not (plugin_py.exists() and plugin_toml.exists()):
            pytest.skip("Example plugin files not found")

        (temp_plugin_dir / "inference.py").write_text(plugin_py.read_text())
        (temp_plugin_dir / "inference.toml").write_text(plugin_toml.read_text())

        # Invalid config - wrong type for llama_port
        registry = PluginRegistry(
            plugin_dir=temp_plugin_dir,
            require_manifest=True,
            plugins_config={
                "inference": {
                    "llama_port": "invalid_port",  # Should be int
                    "model_conf": "/tmp/test.conf",
                }
            },
        )

        # Config validation should raise an error
        with pytest.raises(PluginConfigError, match="must be int"):
            registry.reload_all()

    def test_inference_plugin_health_check(self, temp_plugin_dir: Path) -> None:
        """Test inference plugin health check is defined."""
        plugin_py = Path("swim_server/plugins/examples/inference_plugin.py")
        plugin_toml = Path("swim_server/plugins/examples/inference_plugin.toml")

        if not (plugin_py.exists() and plugin_toml.exists()):
            pytest.skip("Example plugin files not found")

        (temp_plugin_dir / "inference.py").write_text(plugin_py.read_text())
        (temp_plugin_dir / "inference.toml").write_text(plugin_toml.read_text())

        registry = PluginRegistry(plugin_dir=temp_plugin_dir, require_manifest=True)
        registry.reload_all()

        plugin = registry.get("inference")
        assert plugin is not None
        assert plugin.health_check is not None

        result = registry.run_health_check(plugin)
        # Health check should return a result (may be UNHEALTHY if service not running)
        assert result.status in [
            HealthStatus.HEALTHY,
            HealthStatus.UNHEALTHY,
            HealthStatus.DEGRADED,
        ]

    def test_inference_plugin_status_command(self, temp_plugin_dir: Path) -> None:
        """Test inference plugin status command execution."""
        plugin_py = Path("swim_server/plugins/examples/inference_plugin.py")
        plugin_toml = Path("swim_server/plugins/examples/inference_plugin.toml")

        if not (plugin_py.exists() and plugin_toml.exists()):
            pytest.skip("Example plugin files not found")

        (temp_plugin_dir / "inference.py").write_text(plugin_py.read_text())
        (temp_plugin_dir / "inference.toml").write_text(plugin_toml.read_text())

        registry = PluginRegistry(plugin_dir=temp_plugin_dir, require_manifest=True)
        registry.reload_all()

        result = registry.execute_command("inference", "status", {})
        assert result.success
        assert "current_model" in result.data
        assert "services" in result.data
        assert "gpu" in result.data

    def test_inference_plugin_list_models_command(self, temp_plugin_dir: Path) -> None:
        """Test inference plugin list_models command execution."""
        plugin_py = Path("swim_server/plugins/examples/inference_plugin.py")
        plugin_toml = Path("swim_server/plugins/examples/inference_plugin.toml")

        if not (plugin_py.exists() and plugin_toml.exists()):
            pytest.skip("Example plugin files not found")

        (temp_plugin_dir / "inference.py").write_text(plugin_py.read_text())
        (temp_plugin_dir / "inference.toml").write_text(plugin_toml.read_text())

        registry = PluginRegistry(plugin_dir=temp_plugin_dir, require_manifest=True)
        registry.reload_all()

        result = registry.execute_command("inference", "list_models", {})
        assert result.success
        assert "models" in result.data
        assert "current" in result.data


class TestPluginManifestValidation:
    """Tests for plugin manifest validation."""

    def test_plugin_without_manifest_fails_when_required(
        self, temp_plugin_dir: Path
    ) -> None:
        """Test plugin loading fails without manifest when require_manifest=True."""
        plugin_file = temp_plugin_dir / "no_manifest.py"
        plugin_file.write_text('''"""Plugin without manifest."""
PLUGIN_META = {
    "name": "no_manifest",
    "version": "1.0.0",
    "description": "No manifest",
}
''')

        registry = PluginRegistry(plugin_dir=temp_plugin_dir, require_manifest=True)
        loaded, error_count = registry.reload_all()

        assert loaded == 0
        assert error_count >= 1

    def test_plugin_with_manifest_succeeds(self, temp_plugin_dir: Path) -> None:
        """Test plugin loads successfully with manifest."""
        plugin_py = temp_plugin_dir / "test.py"
        plugin_toml = temp_plugin_dir / "test.toml"

        plugin_py.write_text('''"""Test plugin."""
PLUGIN_META = {
    "name": "test",
    "version": "1.0.0",
    "description": "Test plugin",
}
''')

        plugin_toml.write_text("""[plugin]
name = "test"
version = "1.0.0"
description = "Test plugin"
""")

        registry = PluginRegistry(plugin_dir=temp_plugin_dir, require_manifest=True)
        loaded, errors = registry.reload_all()

        assert loaded == 1
        assert "test" in registry.plugins

    def test_manifest_mismatch_raises_error(self, temp_plugin_dir: Path) -> None:
        """Test manifest name/version mismatch raises error."""
        plugin_py = temp_plugin_dir / "mismatch.py"
        plugin_toml = temp_plugin_dir / "mismatch.toml"

        plugin_py.write_text('''"""Plugin with mismatch."""
PLUGIN_META = {
    "name": "actual_name",
    "version": "2.0.0",
    "description": "Mismatch test",
}
''')

        plugin_toml.write_text("""[plugin]
name = "different_name"
version = "1.0.0"
description = "Mismatch test"
""")

        registry = PluginRegistry(plugin_dir=temp_plugin_dir, require_manifest=True)
        loaded, error_count = registry.reload_all()

        assert loaded == 0
        assert error_count >= 1


class TestDependencyResolution:
    """Tests for plugin dependency resolution."""

    def test_dependency_order_loads_correctly(self, temp_plugin_dir: Path) -> None:
        """Test plugins load in correct dependency order."""
        # Create base plugin
        base_py = temp_plugin_dir / "base.py"
        base_toml = temp_plugin_dir / "base.toml"
        base_py.write_text('''"""Base plugin."""
PLUGIN_META = {
    "name": "base",
    "version": "1.0.0",
    "description": "Base plugin",
}
''')
        base_toml.write_text("""[plugin]
name = "base"
version = "1.0.0"
description = "Base plugin"
""")

        # Create dependent plugin
        dep_py = temp_plugin_dir / "dependent.py"
        dep_toml = temp_plugin_dir / "dependent.toml"
        dep_py.write_text('''"""Dependent plugin."""
PLUGIN_META = {
    "name": "dependent",
    "version": "1.0.0",
    "description": "Depends on base",
}
''')
        dep_toml.write_text("""[plugin]
name = "dependent"
version = "1.0.0"
description = "Depends on base"
dependencies = ["base"]
""")

        registry = PluginRegistry(plugin_dir=temp_plugin_dir, require_manifest=True)
        loaded, errors = registry.reload_all()

        assert loaded == 2
        assert errors == 0
        assert "base" in registry.plugins
        assert "dependent" in registry.plugins

    def test_missing_dependency_raises_error(self, temp_plugin_dir: Path) -> None:
        """Test plugin with missing dependency fails to load."""
        # Create plugin with missing dependency
        dep_py = temp_plugin_dir / "dependent.py"
        dep_toml = temp_plugin_dir / "dependent.toml"
        dep_py.write_text('''"""Dependent plugin."""
PLUGIN_META = {
    "name": "dependent",
    "version": "1.0.0",
    "description": "Depends on missing",
}
''')
        dep_toml.write_text("""[plugin]
name = "dependent"
version = "1.0.0"
description = "Depends on missing"
dependencies = ["missing"]
""")

        registry = PluginRegistry(plugin_dir=temp_plugin_dir, require_manifest=True)
        loaded, errors = registry.reload_all()

        assert loaded == 0
        assert errors >= 1

    def test_dependency_cycle_raises_error(self, temp_plugin_dir: Path) -> None:
        """Test dependency cycle detection."""
        from swim_server.plugins.registry import DependencyCycleError

        # Create circular dependency
        plugin_a_py = temp_plugin_dir / "plugin_a.py"
        plugin_a_toml = temp_plugin_dir / "plugin_a.toml"
        plugin_a_py.write_text('''"""Plugin A."""
PLUGIN_META = {
    "name": "plugin_a",
    "version": "1.0.0",
    "description": "Plugin A",
}
''')
        plugin_a_toml.write_text("""[plugin]
name = "plugin_a"
version = "1.0.0"
description = "Plugin A"
dependencies = ["plugin_b"]
""")

        plugin_b_py = temp_plugin_dir / "plugin_b.py"
        plugin_b_toml = temp_plugin_dir / "plugin_b.toml"
        plugin_b_py.write_text('''"""Plugin B."""
PLUGIN_META = {
    "name": "plugin_b",
    "version": "1.0.0",
    "description": "Plugin B",
}
''')
        plugin_b_toml.write_text("""[plugin]
name = "plugin_b"
version = "1.0.0"
description = "Plugin B"
dependencies = ["plugin_a"]
""")

        registry = PluginRegistry(plugin_dir=temp_plugin_dir, require_manifest=True)

        with pytest.raises(DependencyCycleError, match="cycle"):
            registry.reload_all()


class TestVersionPinning:
    """Tests for plugin version pinning."""

    def test_version_pinning_enforces_match(self, temp_plugin_dir: Path) -> None:
        """Test plugin version pinning enforces exact version match."""
        # Create plugin
        plugin_py = temp_plugin_dir / "test.py"
        plugin_toml = temp_plugin_dir / "test.toml"
        plugin_py.write_text('''"""Test plugin."""
PLUGIN_META = {
    "name": "test",
    "version": "2.0.0",
    "description": "Test plugin",
}
''')
        plugin_toml.write_text("""[plugin]
name = "test"
version = "2.0.0"
description = "Test plugin"
""")

        # Pin to different version
        registry = PluginRegistry(
            plugin_dir=temp_plugin_dir,
            require_manifest=True,
            plugin_versions={"test": "1.0.0"},
        )
        loaded, errors = registry.reload_all()

        # Version pinning error should be logged
        assert loaded == 0
        assert errors >= 1
        assert any("pinned version" in err[1] for err in registry.load_errors)

    def test_version_pinning_allows_match(self, temp_plugin_dir: Path) -> None:
        """Test plugin version pinning allows matching version."""
        # Create plugin
        plugin_py = temp_plugin_dir / "test.py"
        plugin_toml = temp_plugin_dir / "test.toml"
        plugin_py.write_text('''"""Test plugin."""
PLUGIN_META = {
    "name": "test",
    "version": "1.0.0",
    "description": "Test plugin",
}
''')
        plugin_toml.write_text("""[plugin]
name = "test"
version = "1.0.0"
description = "Test plugin"
""")

        # Pin to same version
        registry = PluginRegistry(
            plugin_dir=temp_plugin_dir,
            require_manifest=True,
            plugin_versions={"test": "1.0.0"},
        )
        loaded, errors = registry.reload_all()

        assert loaded == 1
        assert errors == 0
        assert "test" in registry.plugins
