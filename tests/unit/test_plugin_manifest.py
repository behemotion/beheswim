"""Tests for plugin.toml manifest sidecar loading."""

import textwrap

from swim_server.plugins.manifest import load_manifest


def test_load_manifest_from_toml(tmp_path):
    toml = textwrap.dedent("""
        [plugin]
        name        = "myplugin"
        version     = "2.0.0"
        author      = "Alex"
        description = "Does stuff"
        min_swims   = "0.2.0"
    """)
    (tmp_path / "myplugin.toml").write_text(toml)
    m = load_manifest(tmp_path / "myplugin.py")
    assert m is not None
    assert m.name == "myplugin"
    assert m.version == "2.0.0"
    assert m.min_swims == "0.2.0"


def test_load_manifest_returns_empty_when_absent(tmp_path):
    """Test load_manifest returns empty manifest when absent (require=False)."""
    m = load_manifest(tmp_path / "nomanifest.py", require=False)
    assert m is not None
    assert m.name == ""
    assert m.version == ""


def test_manifest_config_defaults(tmp_path):
    toml = textwrap.dedent("""
        [plugin]
        name = "mp"
        version = "1.0.0"
        description = "x"

        [plugin.config_defaults]
        port = 9999
        host = "remotehost"
    """)
    (tmp_path / "mp.toml").write_text(toml)
    m = load_manifest(tmp_path / "mp.py")
    assert m.config_defaults == {"port": 9999, "host": "remotehost"}


def test_registry_stores_manifest_on_plugin(tmp_path):
    """Registry sets plugin.manifest when manifest file is present."""
    (tmp_path / "mplug.py").write_text(
        textwrap.dedent("""
        PLUGIN_META = {"name": "mplug", "version": "1.0.0", "description": "test"}
    """)
    )
    (tmp_path / "mplug.toml").write_text(
        textwrap.dedent("""
        [plugin]
        name = "mplug"
        version = "2.5.0"
        description = "test"
    """)
    )
    from swim_server.plugins.registry import PluginRegistry

    registry = PluginRegistry(plugin_dir=tmp_path, plugins_config={})
    registry.reload_all()
    plugin = registry.get("mplug")
    assert plugin is not None
    assert plugin.manifest is not None
    assert plugin.manifest.version == "2.5.0"
