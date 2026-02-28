"""Tests for plugin CONFIG_SCHEMA config injection."""
import textwrap
from pathlib import Path
import pytest
from swim_server.plugins.registry import PluginRegistry


@pytest.fixture
def plugin_with_config(tmp_path):
    """Plugin that declares CONFIG_SCHEMA and configure()."""
    code = textwrap.dedent("""
        from swim_server.plugins.base import CommandResult, HealthCheckResult, HealthStatus

        PLUGIN_META = {"name": "cfgplugin", "version": "1.0.0", "description": "cfg test"}

        CONFIG_SCHEMA = {
            "port": {"type": int, "default": 9000, "description": "Port number"},
            "host": {"type": str, "default": "localhost", "description": "Hostname"},
        }

        _config = {}

        def configure(config: dict) -> None:
            global _config
            _config = config

        def get_config():
            return _config

        COMMANDS = {
            "show_config": {
                "description": "Returns injected config",
                "arguments": [],
                "execute": lambda: CommandResult(success=True, message="ok", data=_config),
            }
        }
    """)
    p = tmp_path / "cfgplugin.py"
    p.write_text(code)
    return tmp_path


def test_configure_called_with_defaults(plugin_with_config):
    """configure() is called with defaults when no user config supplied."""
    registry = PluginRegistry(plugin_dir=plugin_with_config, plugins_config={})
    registry.reload_all()
    plugin = registry.get("cfgplugin")
    assert plugin is not None
    mod = plugin.module
    cfg = mod.get_config()
    assert cfg["port"] == 9000
    assert cfg["host"] == "localhost"


def test_configure_called_with_user_values(plugin_with_config):
    """User config values override defaults."""
    user_cfg = {"cfgplugin": {"port": 1234, "host": "mybox"}}
    registry = PluginRegistry(plugin_dir=plugin_with_config, plugins_config=user_cfg)
    registry.reload_all()
    mod = registry.get("cfgplugin").module
    assert mod.get_config()["port"] == 1234
    assert mod.get_config()["host"] == "mybox"


def test_unknown_config_key_raises(plugin_with_config):
    """Unknown key in user config raises PluginValidationError."""
    from swim_server.plugins.registry import PluginValidationError
    user_cfg = {"cfgplugin": {"port": 8080, "badkey": "x"}}
    registry = PluginRegistry(plugin_dir=plugin_with_config, plugins_config=user_cfg)
    with pytest.raises(PluginValidationError, match="badkey"):
        registry.reload_all()


def test_wrong_type_in_config_raises(plugin_with_config):
    """Wrong type in user config raises PluginValidationError."""
    from swim_server.plugins.registry import PluginValidationError
    user_cfg = {"cfgplugin": {"port": "notanint"}}
    registry = PluginRegistry(plugin_dir=plugin_with_config, plugins_config=user_cfg)
    with pytest.raises(PluginValidationError, match="port"):
        registry.reload_all()


def test_plugin_without_schema_unaffected(tmp_path):
    """Plugin without CONFIG_SCHEMA loads normally."""
    (tmp_path / "plain.py").write_text(textwrap.dedent("""
        PLUGIN_META = {"name": "plain", "version": "1.0.0", "description": "no schema"}
    """))
    registry = PluginRegistry(plugin_dir=tmp_path, plugins_config={"plain": {"x": 1}})
    registry.reload_all()
    assert registry.get("plain") is not None
