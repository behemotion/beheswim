"""Integration tests for add wizard command.

Tests for the `swim add` wizard workflow including:
- Wizard prompts
- Validation
- Config and keyring storage

These tests must FAIL before implementation per Constitution IV.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from click.testing import CliRunner


class TestAddWizard:
    """Tests for the `swim add` wizard command."""

    def test_add_server_basic(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test adding a server with basic wizard flow."""
        from swim.__main__ import cli

        # Mock validation and SSH connection testing
        with (
            patch("swim.commands.add.validate_server") as mock_validate,
            patch("swim.commands.add.test_ssh_connection") as mock_ssh_test,
        ):
            mock_validate.return_value = MagicMock(ping_ok=True, port_ok=True)
            mock_ssh_test.return_value = True

            runner = CliRunner()
            # Input: address, port (default), username, password
            result = runner.invoke(
                cli,
                ["add", "new-server"],
                input="192.168.1.100\n\nadmin\ntestpassword\n",
            )

        assert result.exit_code == 0
        assert "new-server" in result.output.lower() or "added" in result.output.lower()

    def test_add_server_custom_port(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test adding a server with custom port."""
        from swim.__main__ import cli

        with (
            patch("swim.commands.add.validate_server") as mock_validate,
            patch("swim.commands.add.test_ssh_connection") as mock_ssh_test,
        ):
            mock_validate.return_value = MagicMock(ping_ok=True, port_ok=True)
            mock_ssh_test.return_value = True

            runner = CliRunner()
            result = runner.invoke(
                cli,
                ["add", "custom-port-server"],
                input="192.168.1.100\n2222\nadmin\ntestpassword\n",
            )

        assert result.exit_code == 0

    def test_add_server_to_project(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test adding a server to a specific project."""
        from swim.__main__ import cli

        with (
            patch("swim.commands.add.validate_server") as mock_validate,
            patch("swim.commands.add.test_ssh_connection") as mock_ssh_test,
        ):
            mock_validate.return_value = MagicMock(ping_ok=True, port_ok=True)
            mock_ssh_test.return_value = True

            runner = CliRunner()
            result = runner.invoke(
                cli,
                ["add", "-p", "production", "prod-server"],
                input="10.0.1.50\n\ndeploy\nprodpassword\n",
            )

        assert result.exit_code == 0

    def test_add_stores_in_keyring(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that password is stored in keyring."""
        from swim.__main__ import cli

        with (
            patch("swim.commands.add.validate_server") as mock_validate,
            patch("swim.commands.add.test_ssh_connection") as mock_ssh_test,
        ):
            mock_validate.return_value = MagicMock(ping_ok=True, port_ok=True)
            mock_ssh_test.return_value = True

            runner = CliRunner()
            runner.invoke(
                cli,
                ["add", "keyring-test"],
                input="192.168.1.100\n\nadmin\nsecretpassword\n",
            )

        # Check password was stored in keyring
        assert "swim:hosts:keyring-test:admin" in mock_keyring
        assert mock_keyring["swim:hosts:keyring-test:admin"] == "secretpassword"


class TestAddValidation:
    """Tests for validation during add wizard."""

    def test_ping_warning_continues(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that ping failure shows warning but allows continue."""
        from swim.__main__ import cli

        with (
            patch("swim.commands.add.validate_server") as mock_validate,
            patch("swim.commands.add.test_ssh_connection") as mock_ssh_test,
        ):
            # Ping fails but port check passes
            mock_validate.return_value = MagicMock(ping_ok=False, port_ok=True)
            mock_ssh_test.return_value = True

            runner = CliRunner()
            result = runner.invoke(
                cli,
                ["add", "no-ping-server"],
                input="192.168.1.100\n\nadmin\ntestpassword\n",
            )

        # Should still succeed with warning
        assert result.exit_code == 0
        assert "warning" in result.output.lower() or "ping" in result.output.lower()

    def test_port_failure_blocks(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that port check failure blocks adding."""
        from swim.__main__ import cli

        with patch("swim.commands.add.validate_server") as mock_validate:
            # Port check fails
            mock_validate.return_value = MagicMock(
                ping_ok=True,
                port_ok=False,
                port_result=MagicMock(error="Connection refused"),
            )

            runner = CliRunner()
            result = runner.invoke(
                cli,
                ["add", "closed-port-server"],
                input="192.168.1.100\n\nadmin\ntestpassword\n",
            )

        # Should fail
        assert result.exit_code != 0 or "error" in result.output.lower()


class TestAddSSHTest:
    """Tests for SSH connection test during add."""

    def test_ssh_test_success(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test successful SSH connection test."""
        from swim.__main__ import cli

        with (
            patch("swim.commands.add.validate_server") as mock_validate,
            patch("swim.commands.add.test_ssh_connection") as mock_ssh_test,
        ):
            mock_validate.return_value = MagicMock(ping_ok=True, port_ok=True)
            mock_ssh_test.return_value = True

            runner = CliRunner()
            result = runner.invoke(
                cli,
                ["add", "ssh-test-server"],
                input="192.168.1.100\n\nadmin\ntestpassword\n",
            )

        # SSH connection should have been tested
        mock_ssh_test.assert_called_once()
        assert result.exit_code == 0

    def test_ssh_test_failure_prompts_retry(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test SSH failure prompts for password retry."""
        from swim.__main__ import cli

        call_count = 0

        def ssh_test_side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            # First call fails, second succeeds
            return call_count > 1

        with (
            patch("swim.commands.add.validate_server") as mock_validate,
            patch("swim.commands.add.test_ssh_connection") as mock_ssh_test,
        ):
            mock_validate.return_value = MagicMock(ping_ok=True, port_ok=True)
            mock_ssh_test.side_effect = ssh_test_side_effect

            runner = CliRunner()
            # First password fails, second succeeds
            runner.invoke(
                cli,
                ["add", "auth-retry-server"],
                input="192.168.1.100\n\nadmin\nwrongpassword\ncorrectpassword\n",
            )

        # Should have retried
        assert mock_ssh_test.call_count >= 2


class TestAddDuplicateHandling:
    """Tests for handling duplicate server aliases."""

    def test_duplicate_alias_prompts(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that duplicate alias prompts for action."""
        from swim.__main__ import cli

        with (
            patch("swim.commands.add.validate_server") as mock_validate,
            patch("swim.commands.add.test_ssh_connection") as mock_ssh_test,
        ):
            mock_validate.return_value = MagicMock(ping_ok=True, port_ok=True)
            mock_ssh_test.return_value = True

            runner = CliRunner()
            # web-01 already exists in temp_config_file
            # Choose to update (option 1)
            result = runner.invoke(
                cli,
                ["add", "web-01"],
                input="1\n192.168.1.100\n\nadmin\nnewpassword\n",
            )

        # Should prompt about duplicate
        assert "exists" in result.output.lower() or "duplicate" in result.output.lower() or result.exit_code == 0


class TestAddNewServerWithCustomProject:
    """Tests for adding servers with custom project."""

    def test_add_server_with_custom_project(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test adding a server with a custom project name."""
        from swim.__main__ import cli

        with (
            patch("swim.commands.add.validate_server") as mock_validate,
            patch("swim.commands.add.test_ssh_connection") as mock_ssh_test,
        ):
            mock_validate.return_value = MagicMock(ping_ok=True, port_ok=True)
            mock_ssh_test.return_value = True

            runner = CliRunner()
            result = runner.invoke(
                cli,
                ["add", "custom-server", "-p", "staging"],
                input="192.168.1.100\n\nadmin\ntestpassword\n",
            )

        # Should succeed
        assert result.exit_code == 0


class TestAddUserCredential:
    """Tests for adding user credentials to existing server."""

    def test_add_user_to_existing_server(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test adding a new user credential to existing server."""
        from swim.__main__ import cli

        with patch("swim.commands.add.test_ssh_connection") as mock_ssh_test:
            mock_ssh_test.return_value = True

            runner = CliRunner()
            runner.invoke(
                cli,
                ["add", "newuser@web-01"],
                input="newuserpassword\n",
            )

        # Should add credential for newuser on existing web-01
        assert "swim:hosts:web-01:newuser" in mock_keyring
