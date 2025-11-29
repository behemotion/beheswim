"""Integration tests for remove command cascade delete.

Tests for the `swim remove` command workflow including:
- Config file updates
- Keyring cleanup
- Project cascade delete

These tests must FAIL before implementation per Constitution IV.
"""

from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner


class TestRemoveUpdatesConfig:
    """Tests that remove updates config file."""

    def test_remove_server_updates_config(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that removing a server updates the config file."""
        from swim.__main__ import cli
        from swim.core.config import load_config

        # Verify server exists before
        config = load_config()
        assert "web-01" in config.projects["hosts"].servers

        runner = CliRunner()
        runner.invoke(
            cli,
            ["remove", "--force", "web-01"],
        )

        # Reload and verify server is gone
        config = load_config()
        assert "web-01" not in config.projects["hosts"].servers

    def test_remove_project_updates_config(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that removing a project updates the config file."""
        from swim.__main__ import cli
        from swim.core.config import load_config

        # Verify project exists before
        config = load_config()
        assert "production" in config.projects

        runner = CliRunner()
        runner.invoke(
            cli,
            ["remove", "-p", "--force", "production"],
        )

        # Reload and verify project is gone
        config = load_config()
        assert "production" not in config.projects


class TestRemoveCleansKeyring:
    """Tests that remove cleans up keyring."""

    def test_remove_cleans_ssh_credential(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that removing a server cleans SSH credentials."""
        from swim.__main__ import cli

        # Add credential
        mock_keyring["swim:hosts:web-01:admin"] = "password"

        runner = CliRunner()
        runner.invoke(
            cli,
            ["remove", "--force", "web-01"],
        )

        # Credential should be gone
        assert "swim:hosts:web-01:admin" not in mock_keyring

    def test_remove_cleans_sudo_credential(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that removing a server cleans sudo credentials."""
        from swim.__main__ import cli

        # Add sudo credential
        mock_keyring["swim:hosts:web-01:admin:sudo"] = "sudopassword"

        runner = CliRunner()
        runner.invoke(
            cli,
            ["remove", "--force", "web-01"],
        )

        # Sudo credential should be gone
        assert "swim:hosts:web-01:admin:sudo" not in mock_keyring


class TestRemoveProjectCascade:
    """Tests for project cascade delete."""

    def test_remove_project_removes_all_servers(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that removing a project removes all its servers."""
        from swim.__main__ import cli
        from swim.core.config import load_config

        # Verify servers exist in production (use non-default project)
        config = load_config()
        server_count = len(config.projects["production"].servers)
        assert server_count > 0

        runner = CliRunner()
        runner.invoke(
            cli,
            ["remove", "-p", "--force", "production"],
        )

        # Reload and verify project and all servers are gone
        config = load_config()
        assert "production" not in config.projects

    def test_remove_project_cleans_all_credentials(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test that removing a project cleans all server credentials."""
        from swim.__main__ import cli

        # Add credentials for servers in production (api-01 per fixture)
        mock_keyring["swim:production:api-01:deploy"] = "password1"

        runner = CliRunner()
        runner.invoke(
            cli,
            ["remove", "-p", "--force", "production"],
        )

        # All credentials should be gone
        assert "swim:production:api-01:deploy" not in mock_keyring
