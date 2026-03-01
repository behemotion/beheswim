"""Tests for swim config command.

Tests config list, get, set, and reset functionality.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from click.testing import CliRunner

from swim.commands.config import (
    config_cmd,
    get_setting_value,
    set_setting_value,
)
from swim.core.config import Config, load_config


@pytest.fixture
def temp_config_dir():
    """Create a temporary config directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = Path(tmpdir) / "config.toml"
        old_env = os.environ.get("SWIM_CONFIG")
        os.environ["SWIM_CONFIG"] = str(config_path)
        yield config_path
        if old_env:
            os.environ["SWIM_CONFIG"] = old_env
        else:
            os.environ.pop("SWIM_CONFIG", None)


@pytest.fixture
def runner():
    """Create a CLI test runner."""
    return CliRunner()


class TestConfigValidation:
    """Tests for config validation."""

    def test_config_set_validates_port_range(self, temp_config_dir: Path) -> None:
        """Test config set validates port range (T044)."""
        config = Config()

        # Valid port
        set_setting_value(config, "swims.port", 8080)
        assert config.settings.swims.port == 8080

        # Invalid port (too low)
        with pytest.raises(ValueError, match="Port must be"):
            set_setting_value(config, "swims.port", 0)

        # Invalid port (too high)
        with pytest.raises(ValueError, match="Port must be"):
            set_setting_value(config, "swims.port", 70000)

    def test_invalid_port_value_rejected_with_error(
        self, runner: CliRunner, temp_config_dir: Path
    ) -> None:
        """Test invalid port value rejected with error (T047)."""
        result = runner.invoke(config_cmd, ["set", "swims.port", "not-a-number"])
        assert result.exit_code != 0
        assert "Invalid value" in result.output or "error" in result.output.lower()

    def test_unknown_setting_rejected(self) -> None:
        """Test unknown setting is rejected."""
        config = Config()

        with pytest.raises(KeyError, match="Unknown"):
            set_setting_value(config, "unknown.setting", "value")

    def test_positive_timeout_validation(self) -> None:
        """Test timeout must be positive."""
        config = Config()

        with pytest.raises(ValueError, match="positive"):
            set_setting_value(config, "swims.plugin_timeout", -1)

        with pytest.raises(ValueError, match="positive"):
            set_setting_value(config, "swims.command_timeout", 0)


class TestConfigPersistence:
    """Tests for config persistence."""

    def test_config_set_persists_to_toml_file(
        self, runner: CliRunner, temp_config_dir: Path
    ) -> None:
        """Test config set persists to TOML file (T045)."""
        # Set a value
        result = runner.invoke(config_cmd, ["set", "swims.port", "9090"])
        assert result.exit_code == 0

        # Verify it persists
        config = load_config()
        assert config.settings.swims.port == 9090

        # Verify file exists
        assert temp_config_dir.exists()

    def test_config_reset_restores_default(
        self, runner: CliRunner, temp_config_dir: Path
    ) -> None:
        """Test config reset restores default value."""
        # Set a non-default value
        result = runner.invoke(config_cmd, ["set", "swims.port", "9090"])
        assert result.exit_code == 0

        # Reset to default
        result = runner.invoke(config_cmd, ["reset", "swims.port"])
        assert result.exit_code == 0

        # Verify default is restored
        config = load_config()
        assert config.settings.swims.port == 8018


class TestConfigGet:
    """Tests for config get command."""

    def test_config_get_returns_value(
        self, runner: CliRunner, temp_config_dir: Path
    ) -> None:
        """Test config get returns current value."""
        result = runner.invoke(config_cmd, ["get", "swims.port"])
        assert result.exit_code == 0
        assert "8018" in result.output

    def test_config_get_unknown_key(
        self, runner: CliRunner, temp_config_dir: Path
    ) -> None:
        """Test config get with unknown key."""
        result = runner.invoke(config_cmd, ["get", "unknown.key"])
        assert result.exit_code != 0


class TestConfigList:
    """Tests for config list command."""

    def test_config_list_shows_all_settings(
        self, runner: CliRunner, temp_config_dir: Path
    ) -> None:
        """Test config list shows all settings."""
        result = runner.invoke(config_cmd, ["list"])
        assert result.exit_code == 0

        # Should show settings (Rich table may truncate long names)
        # Just verify table is displayed with key settings
        assert "swims.port" in result.output
        assert "8018" in result.output  # Default port value
        assert "Configuration Settings" in result.output


class TestGetSettingValue:
    """Tests for get_setting_value function."""

    def test_get_all_swims_settings(self) -> None:
        """Test getting all swims settings."""
        config = Config()

        assert get_setting_value(config, "swims.port") == 8018
        assert get_setting_value(config, "swims.plugin_timeout") == 5.0
        assert get_setting_value(config, "swims.command_timeout") == 30.0
        assert get_setting_value(config, "swims.plugin_dir") == "~/.config/swim/plugins"

    def test_get_invalid_key_format(self) -> None:
        """Test getting with invalid key format."""
        config = Config()

        with pytest.raises(KeyError, match="Invalid key format"):
            get_setting_value(config, "invalid")


class TestSetSettingValue:
    """Tests for set_setting_value function."""

    def test_set_all_swims_settings(self) -> None:
        """Test setting all swims settings."""
        config = Config()

        set_setting_value(config, "swims.port", 9090)
        assert config.settings.swims.port == 9090

        set_setting_value(config, "swims.plugin_timeout", 10.0)
        assert config.settings.swims.plugin_timeout == 10.0

        set_setting_value(config, "swims.command_timeout", 60.0)
        assert config.settings.swims.command_timeout == 60.0

        set_setting_value(config, "swims.plugin_dir", "/custom/path")
        assert config.settings.swims.plugin_dir == "/custom/path"

    def test_type_coercion(self) -> None:
        """Test type coercion from string."""
        config = Config()

        # String to int
        set_setting_value(config, "swims.port", "9090")
        assert config.settings.swims.port == 9090
        assert isinstance(config.settings.swims.port, int)

        # String to float
        set_setting_value(config, "swims.plugin_timeout", "10.5")
        assert config.settings.swims.plugin_timeout == 10.5
        assert isinstance(config.settings.swims.plugin_timeout, float)


class TestConfigServerProperties:
    """Tests for server-specific property management."""

    def test_get_server_swims_port(
        self, runner: CliRunner, temp_config_dir: Path
    ) -> None:
        """Test config get servers.web-01.swims_port returns 9000."""
        # Create a config with a server that has swims_port set
        config = Config()
        from swim.core.config import Project, Server

        project = Project(name="hosts")
        server = Server(
            alias="web-01",
            address="192.168.1.10",
            user="admin",
            swims_port=9000,
        )
        project.servers["web-01"] = server
        config.projects["hosts"] = project

        from swim.core.config import save_config

        save_config(config)

        # Get the swims_port
        result = runner.invoke(config_cmd, ["get", "servers.web-01.swims_port"])
        assert result.exit_code == 0
        assert "9000" in result.output

    def test_set_server_swims_port(
        self, runner: CliRunner, temp_config_dir: Path
    ) -> None:
        """Test config set servers.web-01.swims_port 9000 works, verify saved."""
        # Create a config with a server
        config = Config()
        from swim.core.config import Project, Server

        project = Project(name="hosts")
        server = Server(
            alias="web-01",
            address="192.168.1.10",
            user="admin",
        )
        project.servers["web-01"] = server
        config.projects["hosts"] = project

        from swim.core.config import save_config

        save_config(config)

        # Set swims_port
        result = runner.invoke(config_cmd, ["set", "servers.web-01.swims_port", "9000"])
        assert result.exit_code == 0
        assert "Set servers.web-01.swims_port = 9000" in result.output

        # Verify it was saved
        from swim.core.config import load_config

        reloaded = load_config()
        assert "hosts" in reloaded.projects
        assert "web-01" in reloaded.projects["hosts"].servers
        assert reloaded.projects["hosts"].servers["web-01"].swims_port == 9000

    def test_get_server_not_found(
        self, runner: CliRunner, temp_config_dir: Path
    ) -> None:
        """Test config get servers.nonexistent.swims_port returns exit code 1 with 'not found'."""
        result = runner.invoke(config_cmd, ["get", "servers.nonexistent.swims_port"])
        assert result.exit_code == 1
        assert "not found" in result.output.lower()
