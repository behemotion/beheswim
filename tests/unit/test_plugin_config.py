"""Tests for plugin CONFIG_SCHEMA config injection."""
import textwrap

import pytest

from swim_server.plugins.registry import (
    PluginConfigError,
    PluginRegistry,
    PluginValidationError,
)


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
    """Unknown key in user config raises PluginConfigError."""
    user_cfg = {"cfgplugin": {"port": 8080, "badkey": "x"}}
    registry = PluginRegistry(plugin_dir=plugin_with_config, plugins_config=user_cfg)
    with pytest.raises(PluginConfigError, match="badkey"):
        registry.reload_all()


def test_wrong_type_in_config_raises(plugin_with_config):
    """Wrong type in user config raises PluginConfigError."""
    user_cfg = {"cfgplugin": {"port": "notanint"}}
    registry = PluginRegistry(plugin_dir=plugin_with_config, plugins_config=user_cfg)
    with pytest.raises(PluginConfigError, match="port"):
        registry.reload_all()


def test_required_config_key_missing_raises(tmp_path):
    """Required config key (no default) raises PluginConfigError when not provided."""
    (tmp_path / "reqplugin.py").write_text(textwrap.dedent("""
        PLUGIN_META = {"name": "reqplugin", "version": "1.0.0", "description": "req test"}
        CONFIG_SCHEMA = {
            "api_url": {"type": str, "description": "Required API URL"},
        }
        def configure(config: dict) -> None:
            pass
    """))
    registry = PluginRegistry(plugin_dir=tmp_path, plugins_config={})
    with pytest.raises(PluginConfigError, match="api_url"):
        registry.reload_all()


def test_plugin_without_schema_unaffected(tmp_path):
    """Plugin without CONFIG_SCHEMA loads normally."""
    (tmp_path / "plain.py").write_text(textwrap.dedent("""
        PLUGIN_META = {"name": "plain", "version": "1.0.0", "description": "no schema"}
    """))
    registry = PluginRegistry(plugin_dir=tmp_path, plugins_config={"plain": {"x": 1}})
    registry.reload_all()
    assert registry.get("plain") is not None


def test_plugin_config_error_is_subclass_of_validation_error(plugin_with_config):
    """PluginConfigError is a subclass of PluginValidationError for backward compat."""
    assert issubclass(PluginConfigError, PluginValidationError)


def test_logger_injected(tmp_path):
    """set_logger() is called with a Logger named swim_plugins.<name>."""
    import logging
    (tmp_path / "logplug.py").write_text(textwrap.dedent("""
        import logging
        PLUGIN_META = {"name": "logplug", "version": "1.0.0", "description": "log test"}
        _received_logger = None
        def set_logger(log: logging.Logger) -> None:
            global _received_logger
            _received_logger = log
        def get_logger():
            return _received_logger
    """))
    registry = PluginRegistry(plugin_dir=tmp_path, plugins_config={})
    registry.reload_all()
    mod = registry.get("logplug").module
    log = mod.get_logger()
    assert log is not None
    assert isinstance(log, logging.Logger)
    assert log.name == "swim_plugins.logplug"
