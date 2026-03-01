"""Unit tests for SwimsClient."""

from swim.core.port_verification import PortVerificationResult
from swim.core.swims_client import SwimsClient, diagnose_connection_error


class TestSwimsClientInit:
    """Test SwimsClient initialization."""

    def test_requires_explicit_port(self):
        """Test that explicit port is used."""
        client = SwimsClient(host="192.168.1.10", port=9000)
        assert client.port == 9000
        assert client.base_url == "http://192.168.1.10:9000"

    def test_defaults_port_to_8018(self):
        """Test that port defaults to 8018."""
        client = SwimsClient(host="192.168.1.10")
        assert client.port == 8018

    def test_localhost_default(self):
        """Test that localhost and port 8018 are defaults."""
        client = SwimsClient()
        assert client.host == "localhost"
        assert client.port == 8018


class TestSwimsClientErrorMessages:
    """Test error message diagnostics for connection failures."""

    def test_connection_error_includes_port_mismatch_info(self):
        """Test that port mismatch is clearly reported."""
        verification = PortVerificationResult(
            client_port=9000,
            server_port=8018,
            verified=True,
        )
        message = diagnose_connection_error(
            host="192.168.1.10",
            port=9000,
            verification=verification,
        )
        assert "mismatch" in message.lower()
        assert "9000" in message
        assert "8018" in message

    def test_connection_error_service_not_running(self):
        """Test that service not running is clearly reported."""
        verification = PortVerificationResult(
            client_port=9000,
            server_port=9000,
            verified=True,
        )
        message = diagnose_connection_error(
            host="192.168.1.10",
            port=9000,
            verification=verification,
        )
        assert "not running" in message.lower()
