"""Unit tests for port verification."""

from swim.core.port_verification import PortVerificationResult


class TestVerifySwimsPort:
    """Tests for swims port verification."""

    def test_returns_match_when_ports_equal(self):
        """Port verification should return match when ports are equal."""
        result = PortVerificationResult(
            client_port=9000, server_port=9000, verified=True
        )
        assert result.ports_match is True

    def test_returns_mismatch_when_ports_differ(self):
        """Port verification should return mismatch when ports differ."""
        result = PortVerificationResult(
            client_port=9000, server_port=8018, verified=True
        )
        assert result.ports_match is False

    def test_returns_not_verified_on_ssh_failure(self):
        """Port verification should handle SSH failures gracefully."""
        result = PortVerificationResult(
            client_port=9000, server_port=None, verified=False, error="SSH failed"
        )
        assert result.verified is False
        assert result.ports_match is None
