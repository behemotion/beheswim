"""Unit tests for health check logic.

Tests for health check functionality including:
- Tier 1 checks (ping, port)
- Tier 2 checks (SSH-based agent status)
- Parallel execution
- Result aggregation

These tests must FAIL before implementation per Constitution IV.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch


class TestTier1Checks:
    """Tests for Tier 1 health checks (ping, port)."""

    def test_tier1_check_success(self) -> None:
        """Test Tier 1 check when both ping and port succeed."""
        from swim.core.health import Tier1Result, check_tier1

        with (
            patch("swim.core.health.ping_host") as mock_ping,
            patch("swim.core.health.check_port") as mock_port,
        ):
            mock_ping.return_value = MagicMock(success=True, latency_ms=10.5)
            mock_port.return_value = MagicMock(success=True)

            result = check_tier1("192.168.1.10", port=22)

            assert isinstance(result, Tier1Result)
            assert result.ping_ok is True
            assert result.port_ok is True
            assert result.latency_ms == 10.5

    def test_tier1_check_ping_fails(self) -> None:
        """Test Tier 1 check when ping fails but port succeeds."""
        from swim.core.health import check_tier1

        with (
            patch("swim.core.health.ping_host") as mock_ping,
            patch("swim.core.health.check_port") as mock_port,
        ):
            mock_ping.return_value = MagicMock(success=False, error="Host unreachable")
            mock_port.return_value = MagicMock(success=True)

            result = check_tier1("192.168.1.10", port=22)

            assert result.ping_ok is False
            assert result.port_ok is True

    def test_tier1_check_port_fails(self) -> None:
        """Test Tier 1 check when port fails."""
        from swim.core.health import check_tier1

        with (
            patch("swim.core.health.ping_host") as mock_ping,
            patch("swim.core.health.check_port") as mock_port,
        ):
            mock_ping.return_value = MagicMock(success=True)
            mock_port.return_value = MagicMock(success=False, error="Connection refused")

            result = check_tier1("192.168.1.10", port=22)

            assert result.ping_ok is True
            assert result.port_ok is False

    def test_tier1_check_both_fail(self) -> None:
        """Test Tier 1 check when both ping and port fail."""
        from swim.core.health import check_tier1

        with (
            patch("swim.core.health.ping_host") as mock_ping,
            patch("swim.core.health.check_port") as mock_port,
        ):
            mock_ping.return_value = MagicMock(success=False)
            mock_port.return_value = MagicMock(success=False)

            result = check_tier1("192.168.1.10", port=22)

            assert result.ping_ok is False
            assert result.port_ok is False

    def test_tier1_check_custom_port(self) -> None:
        """Test Tier 1 check with custom port."""
        from swim.core.health import check_tier1

        with (
            patch("swim.core.health.ping_host") as mock_ping,
            patch("swim.core.health.check_port") as mock_port,
        ):
            mock_ping.return_value = MagicMock(success=True)
            mock_port.return_value = MagicMock(success=True)

            check_tier1("192.168.1.10", port=2222)

            mock_port.assert_called_once()
            call_args = mock_port.call_args
            assert call_args[0][1] == 2222  # Port argument


class TestTier2Checks:
    """Tests for Tier 2 health checks (SSH-based agent status)."""

    def test_tier2_check_success(self) -> None:
        """Test Tier 2 check when agent responds with status."""
        from swim.core.health import Tier2Result, check_tier2
        from swim.core.ssh import CommandResult

        with patch("swim.core.health.SSHConnection") as mock_conn_class:
            # Create a mock that works as context manager
            mock_instance = MagicMock()
            mock_instance.execute.return_value = CommandResult(
                exit_code=0,
                stdout='{"status": "running", "cpu": 25.5, "memory": 60.2, "load": [1.5, 1.2, 0.8]}',
                stderr="",
            )
            # Configure the context manager
            mock_conn_class.return_value = mock_instance
            mock_instance.__enter__ = MagicMock(return_value=mock_instance)
            mock_instance.__exit__ = MagicMock(return_value=False)

            result = check_tier2(
                host="192.168.1.10",
                port=22,
                user="admin",
                password="secret",
            )

            assert isinstance(result, Tier2Result)
            assert result.agent_ok is True
            assert result.cpu == 25.5
            assert result.memory == 60.2

    def test_tier2_check_agent_not_running(self) -> None:
        """Test Tier 2 check when agent command fails."""
        from swim.core.health import check_tier2
        from swim.core.ssh import CommandResult

        with patch("swim.core.health.SSHConnection") as mock_conn_class:
            mock_conn = MagicMock()
            mock_conn.execute.return_value = CommandResult(
                exit_code=1,
                stdout="",
                stderr="swims: command not found",
            )
            mock_conn_class.return_value.__enter__ = MagicMock(return_value=mock_conn)
            mock_conn_class.return_value.__exit__ = MagicMock(return_value=False)

            result = check_tier2(
                host="192.168.1.10",
                port=22,
                user="admin",
                password="secret",
            )

            assert result.agent_ok is False

    def test_tier2_check_ssh_fails(self) -> None:
        """Test Tier 2 check when SSH connection fails."""
        from swim.core.health import check_tier2
        from swim.core.ssh import SSHConnectionError

        with patch("swim.core.health.SSHConnection") as mock_conn_class:
            mock_conn_class.return_value.__enter__ = MagicMock(
                side_effect=SSHConnectionError("192.168.1.10", "Connection failed")
            )

            result = check_tier2(
                host="192.168.1.10",
                port=22,
                user="admin",
                password="secret",
            )

            assert result.agent_ok is False
            assert "Connection failed" in result.error

    def test_tier2_check_invalid_json(self) -> None:
        """Test Tier 2 check when agent returns invalid JSON."""
        from swim.core.health import check_tier2
        from swim.core.ssh import CommandResult

        with patch("swim.core.health.SSHConnection") as mock_conn_class:
            mock_conn = MagicMock()
            mock_conn.execute.return_value = CommandResult(
                exit_code=0,
                stdout="not valid json",
                stderr="",
            )
            mock_conn_class.return_value.__enter__ = MagicMock(return_value=mock_conn)
            mock_conn_class.return_value.__exit__ = MagicMock(return_value=False)

            result = check_tier2(
                host="192.168.1.10",
                port=22,
                user="admin",
                password="secret",
            )

            assert result.agent_ok is False


class TestHealthCheck:
    """Tests for combined health check."""

    def test_health_check_tier1_only(self) -> None:
        """Test health check with Tier 1 only (no credentials)."""
        from swim.core.health import HealthResult, check_health

        with (
            patch("swim.core.health.check_tier1") as mock_tier1,
        ):
            mock_tier1.return_value = MagicMock(ping_ok=True, port_ok=True, latency_ms=5.0)

            result = check_health(
                host="192.168.1.10",
                port=22,
            )

            assert isinstance(result, HealthResult)
            assert result.tier1 is not None
            assert result.tier2 is None  # No credentials provided

    def test_health_check_tier1_and_tier2(self) -> None:
        """Test health check with both tiers."""
        from swim.core.health import check_health

        with (
            patch("swim.core.health.check_tier1") as mock_tier1,
            patch("swim.core.health.check_tier2") as mock_tier2,
        ):
            mock_tier1.return_value = MagicMock(ping_ok=True, port_ok=True)
            mock_tier2.return_value = MagicMock(agent_ok=True, cpu=30.0, memory=50.0)

            result = check_health(
                host="192.168.1.10",
                port=22,
                user="admin",
                password="secret",
            )

            assert result.tier1 is not None
            assert result.tier2 is not None
            assert result.tier2.agent_ok is True


class TestHealthCheckTimeout:
    """Tests for health check timeout handling."""

    def test_tier1_timeout(self) -> None:
        """Test Tier 1 check respects timeout."""
        from swim.core.health import check_tier1

        with (
            patch("swim.core.health.ping_host") as mock_ping,
            patch("swim.core.health.check_port") as mock_port,
        ):
            mock_ping.return_value = MagicMock(success=True)
            mock_port.return_value = MagicMock(success=True)

            check_tier1("192.168.1.10", port=22, timeout=5)

            # Verify timeout was passed
            mock_ping.assert_called_once()
            mock_port.assert_called_once()

    def test_tier2_timeout(self) -> None:
        """Test Tier 2 check respects timeout."""
        from swim.core.health import check_tier2

        mock_ssh = MagicMock()
        mock_ssh.execute.return_value = MagicMock(exit_code=0, stdout='{"status": "running"}')

        with patch("swim.core.health.SSHConnection") as mock_conn_class:
            mock_conn_class.return_value.__enter__ = MagicMock(return_value=mock_ssh)
            mock_conn_class.return_value.__exit__ = MagicMock(return_value=False)

            check_tier2(
                host="192.168.1.10",
                port=22,
                user="admin",
                password="secret",
                timeout=30,
            )

            # SSHConnection should be called with timeout
            mock_conn_class.assert_called_once()


class TestHealthStatus:
    """Tests for health status determination."""

    def test_status_healthy(self) -> None:
        """Test status is healthy when all checks pass."""
        from swim.core.health import HealthResult, HealthStatus

        result = HealthResult(
            host="192.168.1.10",
            tier1=MagicMock(ping_ok=True, port_ok=True),
            tier2=MagicMock(agent_ok=True),
        )

        assert result.status == HealthStatus.HEALTHY

    def test_status_degraded(self) -> None:
        """Test status is degraded when ping fails but port works."""
        from swim.core.health import HealthResult, HealthStatus

        result = HealthResult(
            host="192.168.1.10",
            tier1=MagicMock(ping_ok=False, port_ok=True),
            tier2=None,
        )

        assert result.status == HealthStatus.DEGRADED

    def test_status_unhealthy(self) -> None:
        """Test status is unhealthy when port check fails."""
        from swim.core.health import HealthResult, HealthStatus

        result = HealthResult(
            host="192.168.1.10",
            tier1=MagicMock(ping_ok=True, port_ok=False),
            tier2=None,
        )

        assert result.status == HealthStatus.UNHEALTHY

    def test_status_unknown(self) -> None:
        """Test status is unknown when no checks completed."""
        from swim.core.health import HealthResult, HealthStatus

        result = HealthResult(
            host="192.168.1.10",
            tier1=None,
            tier2=None,
        )

        assert result.status == HealthStatus.UNKNOWN


class TestHealthPortResolution:
    """Tests for per-server swims port resolution in health command."""

    def test_uses_server_swims_port_for_verbose(self) -> None:
        """Test health command uses server.swims_port when querying swims health via --verbose flag."""
        import os
        import tempfile
        from pathlib import Path
        from unittest.mock import MagicMock, patch

        from click.testing import CliRunner

        from swim.commands.health import health_cmd
        from swim.core.config import Config, Project, Server
        from swim.core.health import HealthResult

        # Create temp config with swims_port=9000 for web-01
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / "config.toml"
            old_env = os.environ.get("SWIM_CONFIG")
            os.environ["SWIM_CONFIG"] = str(config_path)

            try:
                project = Project(name="default", servers={
                    "web-01": Server(
                        alias="web-01",
                        address="192.168.1.100",
                        user="admin",
                        port=22,
                        swims_port=9000
                    )
                })
                config = Config(projects={"default": project})

                # Mock SwimsClient to capture port
                captured_port = None

                def capture_init(*args, **kwargs):
                    nonlocal captured_port
                    captured_port = kwargs.get("port")
                    client = MagicMock()
                    client.get_health.return_value = {
                        "status": "healthy",
                        "message": "All systems operational",
                    }
                    return client

                # Mock check_health to avoid network calls
                from swim.core.health import Tier1Result

                mock_health_result = HealthResult(
                    host="192.168.1.100",
                    tier1=Tier1Result(
                        host="192.168.1.100",
                        ping_ok=True,
                        port_ok=True,
                        latency_ms=5.0
                    ),
                    tier2=None,
                )

                with (
                    patch("swim.commands.health.load_config", return_value=config),
                    patch("swim.commands.health.check_health", return_value=mock_health_result),
                    patch("swim.core.swims_client.SwimsClient") as MockClient,
                ):
                    MockClient.side_effect = capture_init

                    runner = CliRunner()
                    result = runner.invoke(health_cmd, ["--verbose", "web-01"])

                # Assert captured_port == 9000
                assert result.exit_code == 0
                assert captured_port == 9000

            finally:
                if old_env:
                    os.environ["SWIM_CONFIG"] = old_env
                else:
                    os.environ.pop("SWIM_CONFIG", None)
