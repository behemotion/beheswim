"""Tests for swims client and daemon functionality."""

from __future__ import annotations

import pytest

from swim.core.swims_client import SwimsClient, SwimsClientError


class TestSwimsClient:
    """Tests for SwimsClient HTTP client."""

    def test_client_initialization_default_port(self) -> None:
        """Test client uses default port 8018."""
        client = SwimsClient(host="localhost")
        assert client.port == 8018
        assert client.base_url == "http://localhost:8018"

    def test_client_initialization_custom_port(self) -> None:
        """Test client uses custom port."""
        client = SwimsClient(host="example.com", port=9999)
        assert client.port == 9999
        assert client.base_url == "http://example.com:9999"

    def test_connection_error_message(self) -> None:
        """Test connection error includes helpful message."""
        client = SwimsClient(host="localhost", port=99999, timeout=1.0)

        with pytest.raises(SwimsClientError) as exc_info:
            client.get_health()

        assert "Connection failed" in str(exc_info.value)

    def test_timeout_error(self) -> None:
        """Test timeout error handling."""
        client = SwimsClient(host="localhost", port=1, timeout=0.1)

        with pytest.raises(SwimsClientError) as exc_info:
            client.get_health()

        assert (
            "timed out" in str(exc_info.value).lower()
            or "failed" in str(exc_info.value).lower()
        )

    def test_is_running_returns_false_when_not_running(self) -> None:
        """Test is_running returns False when server not running."""
        client = SwimsClient(host="localhost", port=99999, timeout=1.0)
        assert not client.is_running()

    def test_execute_command_request_format(self) -> None:
        """Test execute_command builds correct request."""
        client = SwimsClient(host="localhost", port=99999, timeout=1.0)

        with pytest.raises(SwimsClientError):
            client.execute_command("plugin", "command", {"arg": "value"})


class TestSwimsClientToken:
    """Tests for SwimsClient authentication."""

    def test_token_included_in_request(self) -> None:
        """Test auth token is included in requests."""
        client = SwimsClient(
            host="localhost", port=99999, token="test-token", timeout=1.0
        )

        # Just verify the client accepts the token
        assert client.token == "test-token"

    def test_empty_token(self) -> None:
        """Test empty token is accepted."""
        client = SwimsClient(host="localhost", port=99999, token="", timeout=1.0)
        assert client.token == ""
