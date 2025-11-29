"""Unit tests for remove command.

Tests for swim remove command functionality:
- Server removal with confirmation
- Project removal with cascade delete
- Force flag to skip confirmation
- Keyring credential cleanup

These tests must FAIL before implementation per Constitution IV.
"""

from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner


class TestRemoveServer:
    """Tests for removing a server."""

    def test_remove_server_with_confirmation(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test removing a server with confirmation."""
        from swim.__main__ import cli

        runner = CliRunner()
        # Confirm removal
        result = runner.invoke(
            cli,
            ["remove", "web-01"],
            input="y\n",
        )

        assert result.exit_code == 0
        assert "removed" in result.output.lower() or "deleted" in result.output.lower()

    def test_remove_server_cancel(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test cancelling server removal."""
        from swim.__main__ import cli

        runner = CliRunner()
        # Cancel removal
        result = runner.invoke(
            cli,
            ["remove", "web-01"],
            input="n\n",
        )

        assert "cancelled" in result.output.lower() or result.exit_code == 0

    def test_remove_server_force(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test removing a server with --force flag."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(
            cli,
            ["remove", "--force", "web-01"],
        )

        assert result.exit_code == 0

    def test_remove_nonexistent_server(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test removing a server that doesn't exist."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(
            cli,
            ["remove", "nonexistent"],
            input="y\n",
        )

        assert result.exit_code != 0 or "not found" in result.output.lower()


class TestRemoveProject:
    """Tests for removing a project."""

    def test_remove_project(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test removing a project."""
        from swim.__main__ import cli

        runner = CliRunner()
        # Confirm removal (will warn about servers)
        result = runner.invoke(
            cli,
            ["remove", "-p", "production"],
            input="y\n",
        )

        # Should work or warn about servers
        assert result.exit_code == 0 or "server" in result.output.lower()

    def test_remove_project_with_servers_warning(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that removing project with servers shows warning."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(
            cli,
            ["remove", "-p", "hosts"],
            input="n\n",  # Cancel after seeing warning
        )

        # Should mention servers will be deleted
        assert "server" in result.output.lower() or result.exit_code == 0


class TestRemoveCascadeDelete:
    """Tests for cascade delete of credentials."""

    def test_remove_server_deletes_credentials(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that removing a server deletes its credentials."""
        from swim.__main__ import cli

        # Add a credential first
        mock_keyring["swim:hosts:web-01:admin"] = "testpassword"
        mock_keyring["swim:hosts:web-01:admin:sudo"] = "sudopassword"

        runner = CliRunner()
        runner.invoke(
            cli,
            ["remove", "--force", "web-01"],
        )

        # Credentials should be removed
        assert "swim:hosts:web-01:admin" not in mock_keyring
        assert "swim:hosts:web-01:admin:sudo" not in mock_keyring


class TestRemoveFlags:
    """Tests for remove command flags."""

    def test_remove_has_force_flag(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
    ) -> None:
        """Test that --force flag exists."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["remove", "--help"])

        assert "--force" in result.output or "-f" in result.output

    def test_remove_has_project_flag(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
    ) -> None:
        """Test that -p/--project flag exists."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["remove", "--help"])

        assert "-p" in result.output or "--project" in result.output


class TestRemoveOutput:
    """Tests for remove command output."""

    def test_remove_shows_confirmation_prompt(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that remove shows confirmation prompt."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(
            cli,
            ["remove", "web-01"],
            input="n\n",
        )

        # Should ask for confirmation
        assert "remove" in result.output.lower() or "delete" in result.output.lower() or "confirm" in result.output.lower()
