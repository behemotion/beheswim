"""Unit tests for SSH connection module.

Tests for swim/core/ssh.py following TDD approach.
These tests must FAIL before implementation per Constitution IV.
"""

from __future__ import annotations

import errno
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


class TestCliFallback:
    """Tests for the system-ssh fallback used when paramiko cannot open a
    raw socket (macOS Local Network Privacy blocks unsigned interpreters)."""

    def test_falls_back_to_cli_on_no_valid_connections_error(
        self, mock_ssh: MagicMock, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """NoValidConnectionsError wrapping EHOSTUNREACH triggers CLI fallback."""
        import subprocess

        import paramiko

        from swim.core.ssh import SSHConnection

        underlying = OSError(errno.EHOSTUNREACH, "No route to host")
        mock_ssh.connect.side_effect = paramiko.ssh_exception.NoValidConnectionsError(
            {("192.168.1.10", 22): underlying}
        )

        captured_cmds: list[list[str]] = []

        def fake_run(cmd, **kwargs):
            captured_cmds.append(cmd)
            return subprocess.CompletedProcess(cmd, returncode=0, stdout=b"", stderr=b"")

        monkeypatch.setattr(subprocess, "run", fake_run)

        conn = SSHConnection(host="192.168.1.10", port=22, user="admin", key_path="/k")

        with conn:
            assert conn._use_cli is True

        assert captured_cmds, "expected a CLI probe to have been run"
        probe_cmd = captured_cmds[0]
        assert probe_cmd[0] == "ssh"
        assert "-i" in probe_cmd and "/k" in probe_cmd
        assert "admin@192.168.1.10" in probe_cmd

    def test_raises_original_error_when_cli_probe_also_fails(
        self, mock_ssh: MagicMock, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """If the CLI probe fails too, surface the original connection error."""
        import subprocess

        import paramiko

        from swim.core.ssh import SSHConnection, SSHConnectionError

        underlying = OSError(errno.EHOSTUNREACH, "No route to host")
        mock_ssh.connect.side_effect = paramiko.ssh_exception.NoValidConnectionsError(
            {("192.168.1.10", 22): underlying}
        )

        def fake_run(cmd, **kwargs):
            return subprocess.CompletedProcess(
                cmd, returncode=255, stdout=b"", stderr=b"ssh: connect to host 192.168.1.10 port 22: No route to host\n"
            )

        monkeypatch.setattr(subprocess, "run", fake_run)

        conn = SSHConnection(host="192.168.1.10", port=22, user="admin", key_path="/k")

        with pytest.raises(SSHConnectionError), conn:
            pass

    def test_execute_routes_through_cli_after_fallback_activates(
        self, mock_ssh: MagicMock, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Once CLI fallback is active, execute() must not touch paramiko."""
        import subprocess

        import paramiko

        from swim.core.ssh import SSHConnection

        underlying = OSError(errno.EHOSTUNREACH, "No route to host")
        mock_ssh.connect.side_effect = paramiko.ssh_exception.NoValidConnectionsError(
            {("192.168.1.10", 22): underlying}
        )

        calls: list[list[str]] = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            if len(calls) == 1:
                # connect-time probe
                return subprocess.CompletedProcess(cmd, returncode=0, stdout=b"", stderr=b"")
            return subprocess.CompletedProcess(
                cmd, returncode=0, stdout=b"hello\n", stderr=b""
            )

        monkeypatch.setattr(subprocess, "run", fake_run)

        conn = SSHConnection(host="192.168.1.10", port=22, user="admin", key_path="/k")

        with conn:
            result = conn.execute("echo hello")

        assert result.exit_code == 0
        assert result.stdout == "hello\n"
        assert mock_ssh.exec_command.call_count == 0, "paramiko must not be used"
        assert len(calls) == 2
        assert calls[1][-1] == "echo hello"


class TestCliSftpShim:
    """Tests for the scp/ssh-backed SFTP shim used under CLI fallback."""

    def _activate_cli_fallback(
        self, mock_ssh: MagicMock, monkeypatch: pytest.MonkeyPatch
    ):
        import subprocess

        import paramiko

        underlying = OSError(errno.EHOSTUNREACH, "No route to host")
        mock_ssh.connect.side_effect = paramiko.ssh_exception.NoValidConnectionsError(
            {("192.168.1.10", 22): underlying}
        )

        calls: list[list[str]] = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            if cmd[0] == "ssh" and cmd[-1] == "true":
                return subprocess.CompletedProcess(cmd, returncode=0, stdout=b"", stderr=b"")
            if cmd[0] == "scp":
                return subprocess.CompletedProcess(cmd, returncode=0, stdout=b"", stderr=b"")
            if cmd[-1].startswith("stat -c"):
                return subprocess.CompletedProcess(cmd, returncode=0, stdout=b"644\n", stderr=b"")
            if cmd[-1].startswith("chmod"):
                return subprocess.CompletedProcess(cmd, returncode=0, stdout=b"", stderr=b"")
            return subprocess.CompletedProcess(cmd, returncode=1, stdout=b"", stderr=b"unexpected command")

        monkeypatch.setattr(subprocess, "run", fake_run)
        return calls

    def test_put_uses_scp(self, mock_ssh: MagicMock, monkeypatch: pytest.MonkeyPatch) -> None:
        from swim.core.ssh import SSHConnection

        calls = self._activate_cli_fallback(mock_ssh, monkeypatch)
        conn = SSHConnection(host="192.168.1.10", port=22, user="admin", key_path="/k")

        with conn, conn.sftp() as sftp:
            sftp.put("/local/wheel.whl", "/tmp/wheel.whl")

        scp_calls = [c for c in calls if c[0] == "scp"]
        assert len(scp_calls) == 1
        assert scp_calls[0][-2] == "/local/wheel.whl"
        assert scp_calls[0][-1] == "admin@192.168.1.10:/tmp/wheel.whl"

    def test_chmod_and_stat_round_trip(
        self, mock_ssh: MagicMock, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from swim.core.ssh import SSHConnection

        self._activate_cli_fallback(mock_ssh, monkeypatch)
        conn = SSHConnection(host="192.168.1.10", port=22, user="admin", key_path="/k")

        with conn, conn.sftp() as sftp:
            sftp.chmod("/tmp/wheel.whl", 0o644)
            stat_result = sftp.stat("/tmp/wheel.whl")

        assert stat_result.st_mode & 0o777 == 0o644
