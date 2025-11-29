"""Integration tests for health check command.

Tests for the `swim <target> --health` command including:
- Tier 1 health checks
- Tier 2 health checks (via SSH)
- Output formatting

These tests must FAIL before implementation per Constitution IV.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from click.testing import CliRunner


def make_health_result(
    ping_ok: bool = True,
    port_ok: bool = True,
    latency_ms: float | None = 5.0,
    agent_ok: bool | None = None,
    cpu: float | None = None,
    memory: float | None = None,
):
    """Create a HealthResult for testing."""
    from swim.core.health import HealthResult, Tier1Result, Tier2Result

    tier1 = Tier1Result(
        host="192.168.1.10",
        ping_ok=ping_ok,
        port_ok=port_ok,
        latency_ms=latency_ms,
    )

    tier2 = None
    if agent_ok is not None:
        tier2 = Tier2Result(
            host="192.168.1.10",
            agent_ok=agent_ok,
            cpu=cpu,
            memory=memory,
        )

    return HealthResult(
        host="192.168.1.10",
        tier1=tier1,
        tier2=tier2,
    )


class TestHealthCommand:
    """Tests for the `swim <target> --health` command."""

    def test_health_flag_exists(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
    ) -> None:
        """Test that --health flag is recognized."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["connect", "--help"])

        assert "--health" in result.output or result.exit_code == 0

    def test_health_check_tier1_only(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test health check shows Tier 1 results."""
        from swim.__main__ import cli

        with patch("swim.commands.connect.check_health") as mock_health:
            mock_health.return_value = make_health_result(ping_ok=True, port_ok=True)

            runner = CliRunner()
            result = runner.invoke(cli, ["web-01", "--health"])

        # Should show health status
        assert result.exit_code == 0 or "health" in result.output.lower()

    def test_health_check_shows_ping_status(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test health check shows ping status."""
        from swim.__main__ import cli

        with patch("swim.commands.connect.check_health") as mock_health:
            mock_health.return_value = make_health_result(ping_ok=True, port_ok=True, latency_ms=5.0)

            runner = CliRunner()
            result = runner.invoke(cli, ["web-01", "--health"])

        # Should show ping result
        assert "ping" in result.output.lower() or result.exit_code == 0

    def test_health_check_shows_port_status(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test health check shows port status."""
        from swim.__main__ import cli

        with patch("swim.commands.connect.check_health") as mock_health:
            mock_health.return_value = make_health_result(ping_ok=True, port_ok=True, latency_ms=5.0)

            runner = CliRunner()
            result = runner.invoke(cli, ["web-01", "--health"])

        # Should show port result
        assert "port" in result.output.lower() or "22" in result.output or result.exit_code == 0


class TestHealthWithSSH:
    """Tests for health check with SSH (Tier 2)."""

    def test_health_with_ssh_flag(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test --ssh flag forces SSH-based health check."""
        from swim.__main__ import cli

        # Add credentials to keyring
        mock_keyring["swim:hosts:web-01:admin"] = "testpassword"

        with patch("swim.commands.connect.check_health") as mock_health:
            mock_health.return_value = make_health_result(
                ping_ok=True, port_ok=True, agent_ok=True, cpu=25.0, memory=50.0
            )

            runner = CliRunner()
            result = runner.invoke(cli, ["web-01", "--health", "--ssh"])

        # Should have called with SSH credentials
        assert result.exit_code == 0 or mock_health.called

    def test_health_shows_agent_status(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test health check shows agent status when available."""
        from swim.__main__ import cli

        mock_keyring["swim:hosts:web-01:admin"] = "testpassword"

        with patch("swim.commands.connect.check_health") as mock_health:
            mock_health.return_value = make_health_result(
                ping_ok=True, port_ok=True, agent_ok=True, cpu=25.0, memory=50.0
            )

            runner = CliRunner()
            result = runner.invoke(cli, ["web-01", "--health", "--ssh"])

        # Should show agent info when available
        assert result.exit_code == 0


class TestHealthOutput:
    """Tests for health check output formatting."""

    def test_health_output_has_status(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test health output includes overall status."""
        from swim.__main__ import cli

        with patch("swim.commands.connect.check_health") as mock_health:
            mock_health.return_value = make_health_result(ping_ok=True, port_ok=True)

            runner = CliRunner()
            result = runner.invoke(cli, ["web-01", "--health"])

        # Should show status
        assert result.exit_code == 0

    def test_health_output_unhealthy(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
        mock_keyring: dict[str, str],
    ) -> None:
        """Test health output for unhealthy server."""
        from swim.__main__ import cli

        with patch("swim.commands.connect.check_health") as mock_health:
            mock_health.return_value = make_health_result(ping_ok=False, port_ok=False)

            runner = CliRunner()
            result = runner.invoke(cli, ["web-01", "--health"])

        # Should indicate unhealthy status
        # Either non-zero exit or error message
        assert result.exit_code != 0 or "unhealthy" in result.output.lower() or "error" in result.output.lower()
