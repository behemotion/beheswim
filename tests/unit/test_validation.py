"""Unit tests for network validation module.

Tests for swim/core/validation.py following TDD approach.
These tests must FAIL before implementation per Constitution IV.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch


class TestPingHost:
    """Tests for ping_host function."""

    def test_ping_success(self) -> None:
        """Test successful ping to host."""
        from swim.core.validation import ping_host

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0)
            result = ping_host("192.168.1.10")

        assert result.success is True
        assert result.host == "192.168.1.10"

    def test_ping_failure(self) -> None:
        """Test failed ping to host."""
        from swim.core.validation import ping_host

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=1)
            result = ping_host("unreachable.host")

        assert result.success is False
        assert result.host == "unreachable.host"

    def test_ping_timeout(self) -> None:
        """Test ping timeout."""
        import subprocess

        from swim.core.validation import ping_host

        with patch("subprocess.run") as mock_run:
            mock_run.side_effect = subprocess.TimeoutExpired(cmd="ping", timeout=1)
            result = ping_host("slow.host", timeout=1)

        assert result.success is False
        assert "timeout" in result.error.lower()

    def test_ping_custom_timeout(self) -> None:
        """Test ping with custom timeout."""
        from swim.core.validation import ping_host

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0)
            ping_host("192.168.1.10", timeout=5)

        # Verify timeout was passed to subprocess (+1 for buffer)
        call_args = mock_run.call_args
        assert call_args.kwargs.get("timeout") == 6  # timeout + 1


class TestCheckPort:
    """Tests for check_port function."""

    def test_port_open(self) -> None:
        """Test checking an open port."""
        from swim.core.validation import check_port

        with patch("socket.create_connection") as mock_conn:
            mock_socket = MagicMock()
            mock_conn.return_value.__enter__ = MagicMock(return_value=mock_socket)
            mock_conn.return_value.__exit__ = MagicMock(return_value=False)
            result = check_port("192.168.1.10", 22)

        assert result.success is True
        assert result.host == "192.168.1.10"
        assert result.port == 22

    def test_port_closed(self) -> None:
        """Test checking a closed port."""
        from swim.core.validation import check_port

        with patch("socket.create_connection") as mock_conn:
            mock_conn.side_effect = ConnectionRefusedError("Connection refused")
            result = check_port("192.168.1.10", 8080)

        assert result.success is False
        assert "refused" in result.error.lower()

    def test_port_timeout(self) -> None:
        """Test port check timeout."""
        from swim.core.validation import check_port

        with patch("socket.create_connection") as mock_conn:
            mock_conn.side_effect = TimeoutError("Connection timed out")
            result = check_port("192.168.1.10", 22, timeout=5)

        assert result.success is False
        assert "timeout" in result.error.lower()

    def test_port_host_unreachable(self) -> None:
        """Test port check when host is unreachable."""
        from swim.core.validation import check_port

        with patch("socket.create_connection") as mock_conn:
            mock_conn.side_effect = OSError("No route to host")
            result = check_port("unreachable.host", 22)

        assert result.success is False

    def test_port_custom_timeout(self) -> None:
        """Test port check with custom timeout."""
        from swim.core.validation import check_port

        with patch("socket.create_connection") as mock_conn:
            mock_socket = MagicMock()
            mock_conn.return_value.__enter__ = MagicMock(return_value=mock_socket)
            mock_conn.return_value.__exit__ = MagicMock(return_value=False)
            check_port("192.168.1.10", 22, timeout=10)

        call_args = mock_conn.call_args
        assert call_args.kwargs.get("timeout") == 10


class TestValidateServer:
    """Tests for validate_server function."""

    def test_validate_server_all_pass(self) -> None:
        """Test validating a fully accessible server."""
        from swim.core.validation import validate_server

        with (
            patch("swim.core.validation.ping_host") as mock_ping,
            patch("swim.core.validation.check_port") as mock_port,
        ):
            mock_ping.return_value = MagicMock(success=True)
            mock_port.return_value = MagicMock(success=True)

            result = validate_server("192.168.1.10", port=22)

        assert result.ping_ok is True
        assert result.port_ok is True

    def test_validate_server_ping_fails(self) -> None:
        """Test validating a server that fails ping."""
        from swim.core.validation import validate_server

        with (
            patch("swim.core.validation.ping_host") as mock_ping,
            patch("swim.core.validation.check_port") as mock_port,
        ):
            mock_ping.return_value = MagicMock(success=False, error="Host unreachable")
            mock_port.return_value = MagicMock(success=True)

            result = validate_server("192.168.1.10", port=22)

        assert result.ping_ok is False
        assert result.port_ok is True

    def test_validate_server_port_fails(self) -> None:
        """Test validating a server that fails port check."""
        from swim.core.validation import validate_server

        with (
            patch("swim.core.validation.ping_host") as mock_ping,
            patch("swim.core.validation.check_port") as mock_port,
        ):
            mock_ping.return_value = MagicMock(success=True)
            mock_port.return_value = MagicMock(success=False, error="Connection refused")

            result = validate_server("192.168.1.10", port=22)

        assert result.ping_ok is True
        assert result.port_ok is False

    def test_validate_server_both_fail(self) -> None:
        """Test validating an unreachable server."""
        from swim.core.validation import validate_server

        with (
            patch("swim.core.validation.ping_host") as mock_ping,
            patch("swim.core.validation.check_port") as mock_port,
        ):
            mock_ping.return_value = MagicMock(success=False)
            mock_port.return_value = MagicMock(success=False)

            result = validate_server("unreachable.host", port=22)

        assert result.ping_ok is False
        assert result.port_ok is False


class TestValidateAddress:
    """Tests for address validation."""

    def test_validate_ipv4_address(self) -> None:
        """Test validating IPv4 address."""
        from swim.core.validation import is_valid_address

        assert is_valid_address("192.168.1.10") is True
        assert is_valid_address("10.0.0.1") is True
        assert is_valid_address("127.0.0.1") is True

    def test_validate_ipv6_address(self) -> None:
        """Test validating IPv6 address."""
        from swim.core.validation import is_valid_address

        assert is_valid_address("::1") is True
        assert is_valid_address("fe80::1") is True
        assert is_valid_address("2001:db8::1") is True

    def test_validate_hostname(self) -> None:
        """Test validating hostname."""
        from swim.core.validation import is_valid_address

        assert is_valid_address("localhost") is True
        assert is_valid_address("server-01.example.com") is True
        assert is_valid_address("web-01") is True

    def test_invalid_address(self) -> None:
        """Test rejecting invalid addresses."""
        from swim.core.validation import is_valid_address

        assert is_valid_address("") is False
        assert is_valid_address("  ") is False
        assert is_valid_address("invalid..host") is False


class TestValidatePort:
    """Tests for port validation."""

    def test_valid_ports(self) -> None:
        """Test validating valid port numbers."""
        from swim.core.validation import is_valid_port

        assert is_valid_port(22) is True
        assert is_valid_port(1) is True
        assert is_valid_port(65535) is True
        assert is_valid_port(8080) is True

    def test_invalid_ports(self) -> None:
        """Test rejecting invalid port numbers."""
        from swim.core.validation import is_valid_port

        assert is_valid_port(0) is False
        assert is_valid_port(-1) is False
        assert is_valid_port(65536) is False
        assert is_valid_port(100000) is False


class TestValidateAlias:
    """Tests for alias validation."""

    def test_valid_aliases(self) -> None:
        """Test validating valid server aliases."""
        from swim.core.validation import is_valid_alias

        assert is_valid_alias("web-01") is True
        assert is_valid_alias("db_server") is True
        assert is_valid_alias("api01") is True
        assert is_valid_alias("server123") is True

    def test_invalid_aliases(self) -> None:
        """Test rejecting invalid server aliases."""
        from swim.core.validation import is_valid_alias

        assert is_valid_alias("") is False
        assert is_valid_alias("  ") is False
        assert is_valid_alias("-invalid") is False
        assert is_valid_alias("a" * 65) is False  # Too long
