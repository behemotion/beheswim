"""Unit tests for SSH connection module.

Tests for swim/core/ssh.py following TDD approach.
These tests must FAIL before implementation per Constitution IV.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest


class TestSSHClient:
    """Tests for the SSHClient class."""

    def test_connect_with_password(self, mock_ssh: MagicMock) -> None:
        """Test connecting to a server using password authentication."""
        from swim.core.ssh import SSHConnection

        conn = SSHConnection(
            host="192.168.1.10",
            port=22,
            user="admin",
            password="secret123",
        )

        with conn:
            pass

        mock_ssh.connect.assert_called_once_with(
            hostname="192.168.1.10",
            port=22,
            username="admin",
            password="secret123",
            key_filename=None,
            timeout=30,
            look_for_keys=True,
            allow_agent=True,
        )
        mock_ssh.close.assert_called_once()

    def test_connect_with_ssh_key(self, mock_ssh: MagicMock) -> None:
        """Test connecting to a server using SSH key authentication."""
        from swim.core.ssh import SSHConnection

        conn = SSHConnection(
            host="192.168.1.10",
            port=22,
            user="admin",
            key_path="/home/user/.ssh/id_rsa",
        )

        with conn:
            pass

        mock_ssh.connect.assert_called_once_with(
            hostname="192.168.1.10",
            port=22,
            username="admin",
            password=None,
            key_filename="/home/user/.ssh/id_rsa",
            timeout=30,
            look_for_keys=True,
            allow_agent=True,
        )

    def test_connect_with_password_and_key(self, mock_ssh: MagicMock) -> None:
        """Test connecting with both password and SSH key (key passphrase)."""
        from swim.core.ssh import SSHConnection

        conn = SSHConnection(
            host="192.168.1.10",
            port=22,
            user="admin",
            password="keypassphrase",
            key_path="/home/user/.ssh/id_rsa",
        )

        with conn:
            pass

        mock_ssh.connect.assert_called_once_with(
            hostname="192.168.1.10",
            port=22,
            username="admin",
            password="keypassphrase",
            key_filename="/home/user/.ssh/id_rsa",
            timeout=30,
            look_for_keys=True,
            allow_agent=True,
        )

    def test_connect_sets_missing_host_key_policy(self, mock_ssh: MagicMock) -> None:
        """Test that AutoAddPolicy is set for missing host keys."""
        from swim.core.ssh import SSHConnection

        conn = SSHConnection(
            host="192.168.1.10",
            port=22,
            user="admin",
            password="secret",
        )

        with conn:
            pass

        mock_ssh.set_missing_host_key_policy.assert_called_once()

    def test_connect_custom_port(self, mock_ssh: MagicMock) -> None:
        """Test connecting on a non-standard port."""
        from swim.core.ssh import SSHConnection

        conn = SSHConnection(
            host="192.168.1.10",
            port=2222,
            user="admin",
            password="secret",
        )

        with conn:
            pass

        mock_ssh.connect.assert_called_once()
        call_kwargs = mock_ssh.connect.call_args.kwargs
        assert call_kwargs["port"] == 2222


class TestSSHConnectionErrors:
    """Tests for SSH connection error handling."""

    def test_authentication_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test handling of authentication failures."""
        import paramiko

        from swim.core.ssh import SSHAuthenticationError, SSHConnection

        mock_client = MagicMock()
        mock_client.connect.side_effect = paramiko.AuthenticationException("Auth failed")
        monkeypatch.setattr(paramiko, "SSHClient", lambda: mock_client)

        conn = SSHConnection(
            host="192.168.1.10",
            port=22,
            user="admin",
            password="wrongpass",
        )

        with pytest.raises(SSHAuthenticationError) as exc_info, conn:
            pass

        assert "Auth failed" in str(exc_info.value)

    def test_connection_timeout(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test handling of connection timeout."""

        import paramiko

        from swim.core.ssh import SSHConnection, SSHConnectionError

        mock_client = MagicMock()
        mock_client.connect.side_effect = TimeoutError("Connection timed out")
        monkeypatch.setattr(paramiko, "SSHClient", lambda: mock_client)

        conn = SSHConnection(
            host="192.168.1.10",
            port=22,
            user="admin",
            password="secret",
        )

        with pytest.raises(SSHConnectionError) as exc_info, conn:
            pass

        assert "timed out" in str(exc_info.value).lower()

    def test_connection_refused(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test handling of connection refused."""

        import paramiko

        from swim.core.ssh import SSHConnection, SSHConnectionError

        mock_client = MagicMock()
        mock_client.connect.side_effect = OSError("Connection refused")
        monkeypatch.setattr(paramiko, "SSHClient", lambda: mock_client)

        conn = SSHConnection(
            host="192.168.1.10",
            port=22,
            user="admin",
            password="secret",
        )

        with pytest.raises(SSHConnectionError) as exc_info, conn:
            pass

        assert "refused" in str(exc_info.value).lower()

    def test_host_not_found(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test handling of hostname resolution failure."""
        import socket

        import paramiko

        from swim.core.ssh import SSHConnection, SSHConnectionError

        mock_client = MagicMock()
        mock_client.connect.side_effect = socket.gaierror("Name or service not known")
        monkeypatch.setattr(paramiko, "SSHClient", lambda: mock_client)

        conn = SSHConnection(
            host="nonexistent.server.local",
            port=22,
            user="admin",
            password="secret",
        )

        with pytest.raises(SSHConnectionError) as exc_info, conn:
            pass

        assert "nonexistent.server.local" in str(exc_info.value)


class TestSSHExecuteCommand:
    """Tests for executing commands over SSH."""

    def test_execute_command_success(self, mock_ssh: MagicMock) -> None:
        """Test successful command execution."""
        from swim.core.ssh import SSHConnection

        # Setup mock for command execution
        mock_stdout = MagicMock()
        mock_stdout.read.return_value = b"command output\n"
        mock_stdout.channel.recv_exit_status.return_value = 0
        mock_stderr = MagicMock()
        mock_stderr.read.return_value = b""

        mock_ssh.exec_command.return_value = (MagicMock(), mock_stdout, mock_stderr)

        conn = SSHConnection(
            host="192.168.1.10",
            port=22,
            user="admin",
            password="secret",
        )

        with conn as session:
            result = session.execute("echo 'hello'")

        assert result.exit_code == 0
        assert result.stdout == "command output\n"
        assert result.stderr == ""

    def test_execute_command_failure(self, mock_ssh: MagicMock) -> None:
        """Test command execution with non-zero exit code."""
        from swim.core.ssh import SSHConnection

        mock_stdout = MagicMock()
        mock_stdout.read.return_value = b""
        mock_stdout.channel.recv_exit_status.return_value = 1
        mock_stderr = MagicMock()
        mock_stderr.read.return_value = b"command not found\n"

        mock_ssh.exec_command.return_value = (MagicMock(), mock_stdout, mock_stderr)

        conn = SSHConnection(
            host="192.168.1.10",
            port=22,
            user="admin",
            password="secret",
        )

        with conn as session:
            result = session.execute("nonexistent_command")

        assert result.exit_code == 1
        assert result.stderr == "command not found\n"


class TestSSHInteractiveSession:
    """Tests for interactive SSH sessions."""

    def test_start_interactive_session(self, mock_ssh: MagicMock) -> None:
        """Test starting an interactive SSH session."""
        from swim.core.ssh import SSHConnection

        mock_transport = MagicMock()
        mock_channel = MagicMock()
        mock_ssh.get_transport.return_value = mock_transport
        mock_transport.open_session.return_value = mock_channel

        conn = SSHConnection(
            host="192.168.1.10",
            port=22,
            user="admin",
            password="secret",
        )

        with conn as session:
            channel = session.get_interactive_channel()

        mock_channel.get_pty.assert_called_once()
        mock_channel.invoke_shell.assert_called_once()
        assert channel == mock_channel

    def test_interactive_session_sets_pty_size(self, mock_ssh: MagicMock) -> None:
        """Test that PTY is requested with terminal size."""
        from swim.core.ssh import SSHConnection

        mock_transport = MagicMock()
        mock_channel = MagicMock()
        mock_ssh.get_transport.return_value = mock_transport
        mock_transport.open_session.return_value = mock_channel

        conn = SSHConnection(
            host="192.168.1.10",
            port=22,
            user="admin",
            password="secret",
        )

        with conn as session:
            session.get_interactive_channel(width=120, height=40)

        mock_channel.get_pty.assert_called_once_with(
            term="xterm-256color",
            width=120,
            height=40,
        )


class TestSSHConnectionReuse:
    """Tests for SSH connection state management."""

    def test_connection_closed_after_context(self, mock_ssh: MagicMock) -> None:
        """Test that connection is properly closed after context exit."""
        from swim.core.ssh import SSHConnection

        conn = SSHConnection(
            host="192.168.1.10",
            port=22,
            user="admin",
            password="secret",
        )

        with conn:
            pass

        mock_ssh.close.assert_called_once()

    def test_connection_closed_on_exception(self, mock_ssh: MagicMock) -> None:
        """Test that connection is closed even when exception occurs."""
        from swim.core.ssh import SSHConnection

        conn = SSHConnection(
            host="192.168.1.10",
            port=22,
            user="admin",
            password="secret",
        )

        with pytest.raises(ValueError), conn:
            raise ValueError("Test error")

        mock_ssh.close.assert_called_once()


class TestSSHConnectionFactory:
    """Tests for convenience functions."""

    def test_connect_function(self, mock_ssh: MagicMock) -> None:
        """Test the connect convenience function."""
        from swim.core.ssh import connect

        with connect(
            host="192.168.1.10",
            port=22,
            user="admin",
            password="secret",
        ):
            pass

        mock_ssh.connect.assert_called_once()

    def test_execute_command_function(self, mock_ssh: MagicMock) -> None:
        """Test the execute_command convenience function."""
        from swim.core.ssh import execute_command

        mock_stdout = MagicMock()
        mock_stdout.read.return_value = b"output\n"
        mock_stderr = MagicMock()
        mock_stderr.read.return_value = b""
        mock_ssh.exec_command.return_value = (MagicMock(), mock_stdout, mock_stderr)

        result = execute_command(
            host="192.168.1.10",
            port=22,
            user="admin",
            password="secret",
            command="echo test",
        )

        assert result.stdout == "output\n"
        mock_ssh.close.assert_called_once()
