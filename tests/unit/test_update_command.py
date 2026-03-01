"""Tests for swim update command.

Tests command caching and update functionality.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from swim.core.config import Config, Project, Server, load_config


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
    with patch("swim.commands.update.SwimsClient") as MockClient:
        client = MagicMock()
        MockClient.return_value = client

        # Mock list_commands response
        client.list_commands.return_value = {
            "commands": [
                {
                    "plugin": "hello",
                    "command": "greet",
                    "description": "Greet someone",
                    "arguments": [
                        {"name": "name", "type": "string", "required": False, "default": "World"}
                    ],
                },
                {
                    "plugin": "hello",
                    "command": "echo",
                    "description": "Echo a message",
                    "arguments": [
                        {"name": "message", "type": "string", "required": True}
                    ],
                },
            ]
        }

        # Mock list_plugins response
        client.list_plugins.return_value = {
            "plugins": [
                {"name": "hello", "version": "1.0.0"}
            ]
        }

        yield client


class TestUpdateCommand:
    """Tests for swim update command."""

    def test_update_fetches_from_host(
        self, runner: CliRunner, temp_config_dir: Path, mock_swims_client: MagicMock
    ) -> None:
        """Test swim update <host> fetches commands (T070b)."""
        from swim.commands.update import update_cmd

        # Create a config with a server
        project = Project(name="default", servers={
            "web01": Server(alias="web01", address="192.168.1.1", user="admin", port=22)
        })
        config = Config(projects={"default": project})

        with patch("swim.commands.update.load_config", return_value=config):
            result = runner.invoke(update_cmd, ["web01"])

        assert result.exit_code == 0
        mock_swims_client.list_commands.assert_called_once()

    def test_update_all_flag(
        self, runner: CliRunner, temp_config_dir: Path, mock_swims_client: MagicMock
    ) -> None:
        """Test swim update --all fetches from all hosts (T070a)."""
        from swim.commands.update import update_cmd

        # Create a config with multiple servers
        project = Project(name="default", servers={
            "web01": Server(alias="web01", address="192.168.1.1", user="admin", port=22),
            "web02": Server(alias="web02", address="192.168.1.2", user="admin", port=22),
        })
        config = Config(projects={"default": project})

        with patch("swim.commands.update.load_config", return_value=config):
            runner.invoke(update_cmd, ["--all"])

        # Should call list_commands for each server
        assert mock_swims_client.list_commands.call_count == 2

    def test_update_caches_commands(
        self, runner: CliRunner, temp_config_dir: Path, mock_swims_client: MagicMock
    ) -> None:
        """Test swim update caches commands to config (T071)."""
        from swim.commands.update import update_cmd

        project = Project(name="default", servers={
            "web01": Server(alias="web01", address="192.168.1.1", user="admin", port=22)
        })
        config = Config(projects={"default": project})

        with (
            patch("swim.commands.update.load_config", return_value=config),
            patch("swim.commands.update.save_config") as mock_save,
        ):
            runner.invoke(update_cmd, ["web01"])

        # Should save config with cached commands
        mock_save.assert_called_once()
        saved_config = mock_save.call_args[0][0]

        # Verify commands were cached in hosts dict
        assert "192.168.1.1" in saved_config.hosts
        assert len(saved_config.hosts["192.168.1.1"].commands) == 2


class TestUpdateProjectResolution:
    """Tests for project/host resolution in update command."""

    def test_update_project_fetches_all_hosts(
        self, runner: CliRunner, temp_config_dir: Path, mock_swims_client: MagicMock
    ) -> None:
        """Test swim update <project> fetches from all project hosts (T070a)."""
        from swim.commands.update import update_cmd

        project = Project(name="production", servers={
            "web01": Server(alias="web01", address="192.168.1.1", user="admin", port=22),
            "web02": Server(alias="web02", address="192.168.1.2", user="admin", port=22),
        })
        config = Config(projects={"production": project})

        with patch("swim.commands.update.load_config", return_value=config):
            runner.invoke(update_cmd, ["production"])

        # Should call list_commands for each server in the project
        assert mock_swims_client.list_commands.call_count == 2

    def test_update_host_at_project_syntax(
        self, runner: CliRunner, temp_config_dir: Path, mock_swims_client: MagicMock
    ) -> None:
        """Test swim update <host>@<project> fetches from specific host (T070b, T070d)."""
        from swim.commands.update import update_cmd

        project = Project(name="production", servers={
            "web01": Server(alias="web01", address="192.168.1.1", user="admin", port=22),
            "web02": Server(alias="web02", address="192.168.1.2", user="admin", port=22),
        })
        config = Config(projects={"production": project})

        with patch("swim.commands.update.load_config", return_value=config):
            runner.invoke(update_cmd, ["web01@production"])

        # Should only call list_commands once for the specific host
        assert mock_swims_client.list_commands.call_count == 1


class TestCommandCaching:
    """Tests for command caching functionality."""

    def test_commands_persist_across_sessions(
        self, temp_config_dir: Path
    ) -> None:
        """Test cached commands persist across sessions."""
        from datetime import datetime

        from swim.core.config import (
            CachedCommand,
            CachedCommandArg,
            Config,
            HostCache,
            save_config,
        )

        config = Config()

        # Cache some commands using the hosts dict
        config.hosts["192.168.1.1"] = HostCache(
            hostname="192.168.1.1",
            last_updated=datetime.now(),
            plugins=["hello"],
            commands={
                "hello:greet": CachedCommand(
                    plugin_name="hello",
                    command_name="greet",
                    description="Greet someone",
                    arguments=[
                        CachedCommandArg(name="name", type="string", required=False)
                    ],
                ),
            },
        )

        save_config(config)

        # Load config again
        loaded = load_config()

        assert hasattr(loaded, "hosts")
        assert "192.168.1.1" in loaded.hosts
        assert len(loaded.hosts["192.168.1.1"].commands) == 1
        assert "hello:greet" in loaded.hosts["192.168.1.1"].commands
