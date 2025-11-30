"""Tests for swim execute command.

Tests remote command execution functionality.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from swim.core.config import Config, Project, Server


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


@pytest.fixture
def mock_swims_client():
    """Mock SwimsClient for testing."""
    with patch("swim.commands.execute.SwimsClient") as MockClient:
        client = MagicMock()
        MockClient.return_value = client

        # Mock execute_command response
        client.execute_command.return_value = {
            "success": True,
            "message": "Hello, World!",
            "data": {"greeting": "Hello, World!"},
        }

        yield client


class TestExecuteCommand:
    """Tests for swim execute (remote command execution)."""

    def test_execute_plugin_command(
        self, runner: CliRunner, temp_config_dir: Path, mock_swims_client: MagicMock
    ) -> None:
        """Test swim <host> <plugin>:<cmd> executes command (T072)."""
        from swim.commands.execute import execute_cmd

        project = Project(name="default", servers={
            "web01": Server(alias="web01", address="192.168.1.1", user="admin", port=22)
        })
        config = Config(projects={"default": project})

        with patch("swim.commands.execute.load_config", return_value=config):
            result = runner.invoke(execute_cmd, ["web01", "hello:greet"])

        assert result.exit_code == 0
        mock_swims_client.execute_command.assert_called_once_with("hello", "greet", {})

    def test_execute_with_arguments(
        self, runner: CliRunner, temp_config_dir: Path, mock_swims_client: MagicMock
    ) -> None:
        """Test swim <host> <plugin>:<cmd> --arg=value passes arguments."""
        from swim.commands.execute import execute_cmd

        project = Project(name="default", servers={
            "web01": Server(alias="web01", address="192.168.1.1", user="admin", port=22)
        })
        config = Config(projects={"default": project})

        with patch("swim.commands.execute.load_config", return_value=config):
            result = runner.invoke(execute_cmd, ["web01", "hello:greet", "--name=Test"])

        assert result.exit_code == 0
        mock_swims_client.execute_command.assert_called_once_with("hello", "greet", {"name": "Test"})

    def test_execute_shows_output(
        self, runner: CliRunner, temp_config_dir: Path, mock_swims_client: MagicMock
    ) -> None:
        """Test execute command shows result."""
        from swim.commands.execute import execute_cmd

        project = Project(name="default", servers={
            "web01": Server(alias="web01", address="192.168.1.1", user="admin", port=22)
        })
        config = Config(projects={"default": project})

        with patch("swim.commands.execute.load_config", return_value=config):
            result = runner.invoke(execute_cmd, ["web01", "hello:greet"])

        assert "Hello, World!" in result.output

    def test_execute_invalid_command_format(
        self, runner: CliRunner, temp_config_dir: Path
    ) -> None:
        """Test execute with invalid plugin:cmd format."""
        from swim.commands.execute import execute_cmd

        project = Project(name="default", servers={
            "web01": Server(alias="web01", address="192.168.1.1", user="admin", port=22)
        })
        config = Config(projects={"default": project})

        with patch("swim.commands.execute.load_config", return_value=config):
            result = runner.invoke(execute_cmd, ["web01", "invalid"])

        assert result.exit_code != 0
        assert "Invalid command format" in result.output or "plugin:command" in result.output

    def test_execute_failed_command(
        self, runner: CliRunner, temp_config_dir: Path, mock_swims_client: MagicMock
    ) -> None:
        """Test execute handles failed command."""
        from swim.commands.execute import execute_cmd

        mock_swims_client.execute_command.return_value = {
            "success": False,
            "message": "Command failed: unknown error",
        }

        project = Project(name="default", servers={
            "web01": Server(alias="web01", address="192.168.1.1", user="admin", port=22)
        })
        config = Config(projects={"default": project})

        with patch("swim.commands.execute.load_config", return_value=config):
            result = runner.invoke(execute_cmd, ["web01", "hello:fail"])

        assert result.exit_code != 0
        assert "failed" in result.output.lower()


class TestPluginCommandParsing:
    """Tests for plugin:command syntax parsing."""

    def test_parse_simple_command(self) -> None:
        """Test parsing plugin:command syntax (T073)."""
        from swim.commands.execute import parse_plugin_command

        plugin, command = parse_plugin_command("hello:greet")
        assert plugin == "hello"
        assert command == "greet"

    def test_parse_command_with_underscores(self) -> None:
        """Test parsing with underscores in names."""
        from swim.commands.execute import parse_plugin_command

        plugin, command = parse_plugin_command("my_plugin:my_command")
        assert plugin == "my_plugin"
        assert command == "my_command"

    def test_parse_invalid_format_raises(self) -> None:
        """Test invalid format raises exception."""
        from swim.commands.execute import parse_plugin_command

        with pytest.raises(ValueError, match="Invalid"):
            parse_plugin_command("invalid")

        with pytest.raises(ValueError, match="Invalid"):
            parse_plugin_command("too:many:colons")


class TestArgumentParsing:
    """Tests for command argument parsing."""

    def test_parse_key_value_args(self) -> None:
        """Test parsing --key=value arguments."""
        from swim.commands.execute import parse_arguments

        args = parse_arguments(["--name=World", "--count=5"])
        assert args == {"name": "World", "count": "5"}

    def test_parse_flag_args(self) -> None:
        """Test parsing --flag style arguments."""
        from swim.commands.execute import parse_arguments

        args = parse_arguments(["--verbose", "--name=Test"])
        assert args == {"verbose": True, "name": "Test"}

    def test_parse_positional_args(self) -> None:
        """Test parsing positional arguments."""
        from swim.commands.execute import parse_arguments

        args = parse_arguments(["value1", "value2"])
        assert args == {"_positional": ["value1", "value2"]}


class TestExecutePortResolution:
    """Tests for per-server swims port resolution."""

    def test_uses_server_swims_port(
        self, runner: CliRunner, temp_config_dir: Path
    ) -> None:
        """Test execute resolves swims_port from server config."""
        from swim.commands.execute import execute_cmd

        # Create config with server having swims_port=9000
        project = Project(name="default", servers={
            "web-01": Server(
                alias="web-01",
                address="192.168.1.100",
                user="admin",
                port=22,
                swims_port=9000
            )
        })
        config = Config(projects={"default": project})

        # Mock SwimsClient to capture the port used
        captured_port = None

        with (
            patch("swim.commands.execute.load_config", return_value=config),
            patch("swim.commands.execute.SwimsClient") as MockClient
        ):
            # Capture what port was passed to SwimsClient
            def capture_init(*args, **kwargs):
                nonlocal captured_port
                captured_port = kwargs.get("port")
                client = MagicMock()
                client.execute_command.return_value = {
                    "success": True,
                    "message": "Hello!",
                }
                return client

            MockClient.side_effect = capture_init
            result = runner.invoke(execute_cmd, ["web-01", "hello:greet"])

        # Assert the captured port is 9000
        assert result.exit_code == 0
        assert captured_port == 9000
