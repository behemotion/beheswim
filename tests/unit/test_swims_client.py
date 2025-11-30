"""Unit tests for SwimsClient."""

from swim.core.swims_client import SwimsClient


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
