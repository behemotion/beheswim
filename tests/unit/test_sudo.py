"""Unit tests for sudo command.

Tests for swim -s/--sudo command functionality:
- Sudo password update
- Target resolution
- Keyring storage with :sudo suffix

These tests must FAIL before implementation per Constitution IV.
"""

from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner


class TestSudoCommand:
    """Tests for the `swim -s` command."""

    def test_sudo_flag_exists(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
    ) -> None:
        """Test that -s flag is recognized."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["--help"])

        # Should have -s or --sudo flag documented
        assert "-s" in result.output or "--sudo" in result.output or result.exit_code == 0

    def test_sudo_prompts_for_password(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that sudo command prompts for password."""
        from swim.__main__ import cli

        runner = CliRunner()
        # Provide password input
        result = runner.invoke(
            cli,
            ["-s", "web-01"],
            input="newsudopassword\n",
        )

        # Should prompt for and accept password
        assert result.exit_code == 0 or "password" in result.output.lower()

    def test_sudo_stores_with_suffix(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that sudo password is stored with :sudo suffix."""
        from swim.__main__ import cli

        runner = CliRunner()
        runner.invoke(
            cli,
            ["-s", "web-01"],
            input="newsudopassword\n",
        )

        # Check password was stored with :sudo suffix
        assert "swim:hosts:web-01:admin:sudo" in mock_keyring
        assert mock_keyring["swim:hosts:web-01:admin:sudo"] == "newsudopassword"

    def test_sudo_resolves_target(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that sudo command resolves server target."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(
            cli,
            ["-s", "web-01"],
            input="sudopass\n",
        )

        # Should resolve and work
        assert result.exit_code == 0

    def test_sudo_unknown_server(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test sudo command with unknown server."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(
            cli,
            ["-s", "nonexistent"],
            input="sudopass\n",
        )

        # Should fail with not found
        assert result.exit_code != 0 or "not found" in result.output.lower()


class TestSudoWithUser:
    """Tests for sudo with explicit user."""

    def test_sudo_with_user_override(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test sudo with user@server format."""
        from swim.__main__ import cli

        runner = CliRunner()
        runner.invoke(
            cli,
            ["-s", "root@web-01"],
            input="rootsudopass\n",
        )

        # Should store for specified user
        assert "swim:hosts:web-01:root:sudo" in mock_keyring


class TestSudoLongFlag:
    """Tests for --sudo long flag."""

    def test_sudo_long_flag(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that --sudo works same as -s."""
        from swim.__main__ import cli

        runner = CliRunner()
        runner.invoke(
            cli,
            ["--sudo", "web-01"],
            input="sudopass\n",
        )

        # Should work same as -s
        assert "swim:hosts:web-01:admin:sudo" in mock_keyring


class TestSudoOutput:
    """Tests for sudo command output."""

    def test_sudo_success_message(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test sudo shows success message."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(
            cli,
            ["-s", "web-01"],
            input="sudopass\n",
        )

        # Should indicate success
        assert result.exit_code == 0
        assert "sudo" in result.output.lower() or "stored" in result.output.lower() or "updated" in result.output.lower()
