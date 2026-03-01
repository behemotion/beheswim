"""Unit tests for add command.

Tests for swim add command functionality:
- Adding servers with --swims-port flag
- Server configuration validation
- Credential management

These tests must FAIL before implementation per Constitution IV.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from click.testing import CliRunner


class TestAddSwimsPort:
    """Tests for adding a server with --swims-port flag."""

    def test_add_with_swims_port(
        self,
        empty_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test adding a server with --swims-port flag."""
        from swim.__main__ import cli
        from swim.core.config import load_config

        runner = CliRunner()

        # Mock all the interactive prompts and validations
        with (
            patch("swim.commands.add.prompt_address", return_value="192.168.1.10"),
            patch("swim.commands.add.prompt_port", return_value=22),
            patch("swim.commands.add.prompt_username", return_value="admin"),
            patch("swim.commands.add.prompt_password", return_value="secret"),
            patch("swim.commands.add.validate_server") as mock_validate,
            patch("swim.commands.add.test_ssh_connection", return_value=True),
        ):
            # Mock validation to return success
            mock_validation = MagicMock()
            mock_validation.ping_ok = True
            mock_validation.port_ok = True
            mock_validate.return_value = mock_validation

            # Run add command with --swims-port flag
            result = runner.invoke(
                cli,
                ["add", "web-01", "--swims-port", "9000"],
            )

        assert result.exit_code == 0

        # Load config and verify swims_port was set
        config = load_config()
        assert "hosts" in config.projects
        assert "web-01" in config.projects["hosts"].servers
        assert config.projects["hosts"].servers["web-01"].swims_port == 9000

    def test_add_without_swims_port(
        self,
        empty_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test adding a server without --swims-port flag (should be None)."""
        from swim.__main__ import cli
        from swim.core.config import load_config

        runner = CliRunner()

        # Mock all the interactive prompts and validations
        with (
            patch("swim.commands.add.prompt_address", return_value="192.168.1.20"),
            patch("swim.commands.add.prompt_port", return_value=22),
            patch("swim.commands.add.prompt_username", return_value="admin"),
            patch("swim.commands.add.prompt_password", return_value="secret"),
            patch("swim.commands.add.validate_server") as mock_validate,
            patch("swim.commands.add.test_ssh_connection", return_value=True),
        ):
            # Mock validation to return success
            mock_validation = MagicMock()
            mock_validation.ping_ok = True
            mock_validation.port_ok = True
            mock_validate.return_value = mock_validation

            # Run add command without --swims-port flag
            result = runner.invoke(
                cli,
                ["add", "web-02"],
            )

        assert result.exit_code == 0

        # Load config and verify swims_port is None
        config = load_config()
        assert "hosts" in config.projects
        assert "web-02" in config.projects["hosts"].servers
        assert config.projects["hosts"].servers["web-02"].swims_port is None

    def test_add_help_shows_swims_port_option(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
    ) -> None:
        """Test that --swims-port option is shown in help."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["add", "--help"])

        assert "--swims-port" in result.output
        assert "daemon port" in result.output.lower() or "swims" in result.output.lower()
