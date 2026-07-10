"""SSH connection management for Swim.

Provides a context-managed SSH client wrapper using paramiko for:
- Password and SSH key authentication
- Command execution
- Interactive shell sessions

All connections are properly closed when the context exits.
"""

from __future__ import annotations

import errno
import socket
import subprocess
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

import paramiko

if TYPE_CHECKING:
    from paramiko.channel import Channel
    from paramiko.sftp_client import SFTPClient


class SSHError(Exception):
    """Base exception for SSH operations."""

    pass


class SSHConnectionError(SSHError):
    """Raised when SSH connection fails."""

    def __init__(self, host: str, message: str) -> None:
        self.host = host
        super().__init__(f"Failed to connect to {host}: {message}")


class SSHAuthenticationError(SSHError):
    """Raised when SSH authentication fails."""

    def __init__(self, message: str) -> None:
        super().__init__(f"Authentication failed: {message}")


_LOCAL_NETWORK_PRIVACY_ERRNOS = {errno.ENETUNREACH, errno.EHOSTUNREACH}


def _is_local_network_privacy_error(exc: OSError) -> bool:
    """Detect macOS Local Network Privacy blocking a raw socket connect.

    macOS silently blocks raw-socket connections (ENETUNREACH/EHOSTUNREACH)
    from unsigned/ad-hoc-signed Python interpreters (e.g. uv-managed venvs)
    even when the host is reachable. paramiko aggregates per-address
    failures into ``NoValidConnectionsError``, which reports ``errno=None``
    on itself but keeps the real per-address errors in ``.errors``.

    Args:
        exc: The OSError raised by paramiko's connect().

    Returns:
        True if this looks like the local network privacy block.
    """
    if isinstance(exc, paramiko.ssh_exception.NoValidConnectionsError):
        return any(
            getattr(sub_exc, "errno", None) in _LOCAL_NETWORK_PRIVACY_ERRNOS
            for sub_exc in exc.errors.values()
        )
    return exc.errno in _LOCAL_NETWORK_PRIVACY_ERRNOS


@dataclass
class CommandResult:
    """Result of executing a command over SSH."""

    exit_code: int
    stdout: str
    stderr: str


class SSHConnection:
    """Context-managed SSH connection.

    Example:
        conn = SSHConnection(host="192.168.1.10", port=22, user="admin", password="secret")
        with conn as session:
            result = session.execute("uptime")
            print(result.stdout)
    """

    def __init__(
        self,
        host: str,
        port: int,
        user: str,
        password: str | None = None,
        key_path: str | None = None,
        timeout: int = 30,
    ) -> None:
        """Initialize SSH connection parameters.

        Args:
            host: The hostname or IP address.
            port: The SSH port.
            user: The username for authentication.
            password: Optional password for authentication or key passphrase.
            key_path: Optional path to SSH private key.
            timeout: Connection timeout in seconds.
        """
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.key_path = key_path
        self.timeout = timeout
        self._client: paramiko.SSHClient | None = None
        self._use_cli: bool = False

    def _ssh_cli_base(self) -> list[str]:
        """Build the base system `ssh` command for this connection.

        Returns:
            Argument list, missing only the remote command.
        """
        cmd = [
            "ssh",
            "-o", "BatchMode=yes",
            "-o", f"ConnectTimeout={self.timeout}",
            "-o", "StrictHostKeyChecking=accept-new",
            "-p", str(self.port),
        ]
        if self.key_path:
            cmd += ["-i", self.key_path]
        cmd.append(f"{self.user}@{self.host}")
        return cmd

    def _execute_via_cli(self, command: str) -> CommandResult:
        """Run a command through the system `ssh` binary.

        Used when paramiko cannot open a raw socket (see
        `_is_local_network_privacy_error`); the system `ssh` binary is
        Apple-signed and exempt from that restriction.

        Args:
            command: The command to execute remotely.

        Returns:
            CommandResult with exit code, stdout, and stderr.

        Raises:
            SSHError: If the local `ssh` binary is not installed, or the
                command times out.
        """
        cmd = self._ssh_cli_base() + [command]
        try:
            proc = subprocess.run(
                cmd, capture_output=True, timeout=self.timeout + 5
            )
        except subprocess.TimeoutExpired:
            raise SSHError("Command timed out") from None
        except FileNotFoundError:
            raise SSHError("ssh binary not found for CLI fallback") from None

        return CommandResult(
            exit_code=proc.returncode,
            stdout=proc.stdout.decode("utf-8", errors="replace"),
            stderr=proc.stderr.decode("utf-8", errors="replace"),
        )

    def _verify_cli_fallback(self) -> None:
        """Probe connectivity/auth via the system ssh binary.

        Raises:
            SSHAuthenticationError: If the probe fails on authentication.
            SSHConnectionError: If the probe fails for any other reason.
        """
        result = self._execute_via_cli("true")
        if result.exit_code == 0:
            return
        stderr = result.stderr.strip()
        if "permission denied" in stderr.lower():
            raise SSHAuthenticationError(stderr or "ssh CLI authentication failed")
        raise SSHConnectionError(
            self.host, stderr or f"ssh CLI exited {result.exit_code}"
        )

    def __enter__(self) -> SSHConnection:
        """Connect to the SSH server.

        Returns:
            Self for chaining.

        Raises:
            SSHConnectionError: If connection fails.
            SSHAuthenticationError: If authentication fails.
        """
        self._client = paramiko.SSHClient()
        self._client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        try:
            self._client.connect(
                hostname=self.host,
                port=self.port,
                username=self.user,
                password=self.password,
                key_filename=self.key_path,
                timeout=self.timeout,
                look_for_keys=True,
                allow_agent=True,
            )
        except paramiko.AuthenticationException as e:
            self._client.close()
            raise SSHAuthenticationError(str(e)) from e
        except TimeoutError as e:
            self._client.close()
            raise SSHConnectionError(self.host, f"Connection timed out: {e}") from e
        except socket.gaierror as e:
            self._client.close()
            raise SSHConnectionError(self.host, f"Host not found: {e}") from e
        except OSError as e:
            if _is_local_network_privacy_error(e):
                self._verify_cli_fallback()
                self._use_cli = True
                return self
            self._client.close()
            raise SSHConnectionError(self.host, f"Connection refused: {e}") from e
        except Exception as e:
            self._client.close()
            raise SSHConnectionError(self.host, str(e)) from e

        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Close the SSH connection."""
        if self._client is not None:
            self._client.close()
            self._client = None

    def execute(self, command: str) -> CommandResult:
        """Execute a command on the remote server.

        Args:
            command: The command to execute.

        Returns:
            CommandResult with exit code, stdout, and stderr.

        Raises:
            SSHError: If not connected.
        """
        if self._use_cli:
            return self._execute_via_cli(command)

        if self._client is None:
            raise SSHError("Not connected")

        stdin, stdout, stderr = self._client.exec_command(command)
        exit_code = stdout.channel.recv_exit_status()

        return CommandResult(
            exit_code=exit_code,
            stdout=stdout.read().decode("utf-8"),
            stderr=stderr.read().decode("utf-8"),
        )

    @contextmanager
    def sftp(self) -> Generator[SFTPClient]:
        """Open an SFTP session as a context manager.

        Yields:
            Paramiko SFTPClient for file transfer operations.

        Raises:
            SSHError: If not connected.
        """
        if self._client is None:
            raise SSHError("Not connected")
        sftp_client = self._client.open_sftp()
        try:
            yield sftp_client
        finally:
            sftp_client.close()

    def get_interactive_channel(
        self,
        width: int = 80,
        height: int = 24,
        term: str = "xterm-256color",
    ) -> Channel:
        """Get an interactive shell channel.

        Args:
            width: Terminal width in characters.
            height: Terminal height in rows.
            term: Terminal type.

        Returns:
            Paramiko channel for interactive session.

        Raises:
            SSHError: If not connected.
        """
        if self._client is None:
            raise SSHError("Not connected")

        transport = self._client.get_transport()
        if transport is None:
            raise SSHError("No transport available")

        channel = transport.open_session()
        channel.get_pty(term=term, width=width, height=height)
        channel.invoke_shell()

        return channel


def connect(
    host: str,
    port: int,
    user: str,
    password: str | None = None,
    key_path: str | None = None,
    timeout: int = 30,
) -> SSHConnection:
    """Create and return an SSH connection context manager.

    Convenience function for creating SSHConnection instances.

    Args:
        host: The hostname or IP address.
        port: The SSH port.
        user: The username for authentication.
        password: Optional password for authentication.
        key_path: Optional path to SSH private key.
        timeout: Connection timeout in seconds.

    Returns:
        SSHConnection context manager.
    """
    return SSHConnection(
        host=host,
        port=port,
        user=user,
        password=password,
        key_path=key_path,
        timeout=timeout,
    )


def execute_command(
    host: str,
    port: int,
    user: str,
    password: str | None = None,
    key_path: str | None = None,
    command: str = "",
    timeout: int = 30,
) -> CommandResult:
    """Execute a single command over SSH.

    Opens a connection, executes the command, and closes.

    Args:
        host: The hostname or IP address.
        port: The SSH port.
        user: The username for authentication.
        password: Optional password for authentication.
        key_path: Optional path to SSH private key.
        command: The command to execute.
        timeout: Connection timeout in seconds.

    Returns:
        CommandResult with exit code, stdout, and stderr.
    """
    with connect(host, port, user, password, key_path, timeout) as conn:
        return conn.execute(command)
