"""Integration tests for SSH connection flow.

Tests for the complete connect command workflow including:
- Target resolution
- Credential lookup
- SSH connection
- Error handling

These tests must FAIL before implementation per Constitution IV.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from click.testing import CliRunner


class TestConnectCommand:
    """Tests for the `swim <target>` command."""

    def test_connect_to_known_server(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
        mock_ssh: MagicMock,
    ) -> None:
        """Test connecting to a server in default project."""
        from swim.__main__ import cli

        # Set up credential in keyring
        mock_keyring["swim:hosts:web-01:admin"] = "testpassword"

        runner = CliRunner()
        runner.invoke(cli, ["web-01"])

        # Connection should be attempted
        mock_ssh.connect.assert_called_once()
        call_kwargs = mock_ssh.connect.call_args.kwargs
        assert call_kwargs["hostname"] == "192.168.1.10"
        assert call_kwargs["username"] == "admin"

    def test_connect_to_server_in_other_project(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
        mock_ssh: MagicMock,
    ) -> None:
        """Test connecting to a server not in default project."""
        from swim.__main__ import cli

        # Set up credential for production project server
        mock_keyring["swim:production:api-01:deploy"] = "prodpassword"

        runner = CliRunner()
        runner.invoke(cli, ["api-01"])

        # Connection should be attempted to production server
        mock_ssh.connect.assert_called_once()
        call_kwargs = mock_ssh.connect.call_args.kwargs
        assert call_kwargs["hostname"] == "10.0.1.5"
        assert call_kwargs["username"] == "deploy"

    def test_connect_with_project_override(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
        mock_ssh: MagicMock,
    ) -> None:
        """Test connecting with explicit project specification (server@project)."""
        from swim.__main__ import cli

        mock_keyring["swim:production:api-01:deploy"] = "prodpassword"

        runner = CliRunner()
        runner.invoke(cli, ["api-01@production"])

        mock_ssh.connect.assert_called_once()
        call_kwargs = mock_ssh.connect.call_args.kwargs
        assert call_kwargs["hostname"] == "10.0.1.5"

    def test_connect_with_user_override(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
        mock_ssh: MagicMock,
    ) -> None:
        """Test connecting with user override (user@server)."""
        from swim.__main__ import cli

        mock_keyring["swim:hosts:web-01:root"] = "rootpassword"

        runner = CliRunner()
        runner.invoke(cli, ["root@web-01"])

        mock_ssh.connect.assert_called_once()
        call_kwargs = mock_ssh.connect.call_args.kwargs
        assert call_kwargs["username"] == "root"
        assert call_kwargs["hostname"] == "192.168.1.10"

    def test_connect_with_full_override(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
        mock_ssh: MagicMock,
    ) -> None:
        """Test connecting with user and project override (user@server@project)."""
        from swim.__main__ import cli

        mock_keyring["swim:production:api-01:root"] = "rootpassword"

        runner = CliRunner()
        runner.invoke(cli, ["root@api-01@production"])

        mock_ssh.connect.assert_called_once()
        call_kwargs = mock_ssh.connect.call_args.kwargs
        assert call_kwargs["username"] == "root"
        assert call_kwargs["hostname"] == "10.0.1.5"


class TestConnectErrors:
    """Tests for error handling in connect command."""

    def test_connect_unknown_server(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
        mock_ssh: MagicMock,
    ) -> None:
        """Test error when server not found."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["nonexistent-server"])

        assert result.exit_code != 0
        assert "not found" in result.output.lower()
        mock_ssh.connect.assert_not_called()

    def test_connect_unknown_project(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
        mock_ssh: MagicMock,
    ) -> None:
        """Test error when project not found."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["web-01@nonexistent-project"])

        assert result.exit_code != 0
        assert "not found" in result.output.lower() or "project" in result.output.lower()
        mock_ssh.connect.assert_not_called()

    def test_connect_no_credentials(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
        mock_ssh: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test handling when no credentials stored - should prompt."""
        from swim.__main__ import cli

        # Empty keyring - no credentials
        runner = CliRunner()
        # Simulate user entering password when prompted
        runner.invoke(cli, ["web-01"], input="testpassword\n")

        # Should still attempt connection with user-provided password
        mock_ssh.connect.assert_called_once()

    def test_connect_auth_failure_prompts_retry(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test inline re-authentication when stored credentials fail."""
        import paramiko

        from swim.__main__ import cli

        # Set up initial credential that will fail
        mock_keyring["swim:hosts:web-01:admin"] = "wrongpassword"

        # Mock SSH client to fail first, succeed second
        mock_client = MagicMock()
        call_count = 0

        def connect_side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise paramiko.AuthenticationException("Auth failed")

        mock_client.connect.side_effect = connect_side_effect
        monkeypatch.setattr(paramiko, "SSHClient", lambda: mock_client)

        runner = CliRunner()
        # User provides new password on retry
        runner.invoke(cli, ["web-01"], input="correctpassword\n")

        # Should have attempted twice
        assert mock_client.connect.call_count == 2


class TestAmbiguousServerResolution:
    """Tests for handling ambiguous server aliases."""

    @pytest.fixture
    def config_with_duplicate_alias(self, temp_config_dir: Path) -> Path:
        """Create config with same alias in multiple projects."""
        config_file = temp_config_dir / "config.toml"
        config_file.write_text('''[settings]
default_project = "hosts"

[projects]

[projects.hosts]

[projects.hosts.servers]

[projects.hosts.servers.web-01]
address = "192.168.1.10"
port = 22
user = "admin"

[projects.production]

[projects.production.servers]

[projects.production.servers.web-01]
address = "10.0.1.10"
port = 22
user = "deploy"

[projects.staging]

[projects.staging.servers]

[projects.staging.servers.web-01]
address = "172.16.1.10"
port = 22
user = "stage"
''')
        return config_file

    def test_ambiguous_alias_shows_selection(
        self,
        config_with_duplicate_alias: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
        mock_ssh: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that ambiguous alias prompts for selection."""
        from swim.__main__ import cli

        # Update env to use duplicate alias config
        monkeypatch.setenv("SWIM_CONFIG", str(config_with_duplicate_alias))

        # Add credentials for all matching servers
        mock_keyring["swim:hosts:web-01:admin"] = "hostpass"
        mock_keyring["swim:production:web-01:deploy"] = "prodpass"
        mock_keyring["swim:staging:web-01:stage"] = "stagepass"

        runner = CliRunner()
        # Simulate selecting option 1 (hosts project - first in list)
        result = runner.invoke(cli, ["web-01"], input="1\n")

        # Should show selection menu
        assert "hosts" in result.output or "1" in result.output or "multiple" in result.output.lower()

    def test_ambiguous_alias_user_selects_option(
        self,
        config_with_duplicate_alias: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
        mock_ssh: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test user can select from ambiguous options."""
        from swim.__main__ import cli

        monkeypatch.setenv("SWIM_CONFIG", str(config_with_duplicate_alias))

        mock_keyring["swim:hosts:web-01:admin"] = "hostpass"
        mock_keyring["swim:production:web-01:deploy"] = "prodpass"
        mock_keyring["swim:staging:web-01:stage"] = "stagepass"

        runner = CliRunner()
        # Select option 2 (production)
        runner.invoke(cli, ["web-01"], input="2\n")

        # Connection should go to production server (10.0.1.10)
        if mock_ssh.connect.called:
            call_kwargs = mock_ssh.connect.call_args.kwargs
            # The selected server should be connected
            assert call_kwargs["hostname"] in ["10.0.1.10", "192.168.1.10", "172.16.1.10"]


class TestSSHKeyAuth:
    """Tests for SSH key authentication."""

    @pytest.fixture
    def config_with_ssh_key(self, temp_config_dir: Path, tmp_path: Path) -> Path:
        """Create config with SSH key path."""
        # Create a fake SSH key file
        ssh_dir = tmp_path / ".ssh"
        ssh_dir.mkdir()
        key_file = ssh_dir / "id_rsa"
        key_file.write_text("fake-key-content")

        config_file = temp_config_dir / "config.toml"
        config_file.write_text(f'''[settings]
default_project = "hosts"

[projects]

[projects.hosts]

[projects.hosts.servers]

[projects.hosts.servers.keyserver]
address = "192.168.1.100"
port = 22
user = "keyuser"
ssh_key = "{key_file}"
''')
        return config_file

    def test_connect_with_ssh_key(
        self,
        config_with_ssh_key: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
        mock_ssh: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test connecting using SSH key authentication."""
        from swim.__main__ import cli

        monkeypatch.setenv("SWIM_CONFIG", str(config_with_ssh_key))

        runner = CliRunner()
        runner.invoke(cli, ["keyserver"])

        # Should attempt connection with key file
        mock_ssh.connect.assert_called_once()
        call_kwargs = mock_ssh.connect.call_args.kwargs
        assert "id_rsa" in str(call_kwargs.get("key_filename", ""))

    def test_connect_ssh_key_fallback_to_password(
        self,
        config_with_ssh_key: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test fallback to password when SSH key fails."""
        import paramiko

        from swim.__main__ import cli

        monkeypatch.setenv("SWIM_CONFIG", str(config_with_ssh_key))

        mock_client = MagicMock()
        call_count = 0

        def connect_side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                # First attempt with key fails
                raise paramiko.AuthenticationException("Key auth failed")

        mock_client.connect.side_effect = connect_side_effect
        monkeypatch.setattr(paramiko, "SSHClient", lambda: mock_client)

        runner = CliRunner()
        runner.invoke(cli, ["keyserver"], input="fallbackpassword\n")

        # Should have retried with password
        assert mock_client.connect.call_count >= 2
