"""Health check functionality for Swim.

Provides Tier 1 (network) and Tier 2 (SSH/agent) health checks
with parallel execution and result aggregation.
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from enum import Enum

from swim.core.ssh import SSHConnection, SSHConnectionError
from swim.core.validation import check_port, ping_host


class HealthStatus(Enum):
    """Overall health status."""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


@dataclass
class Tier1Result:
    """Result of Tier 1 health checks (ping, port)."""

    host: str
    ping_ok: bool
    port_ok: bool
    latency_ms: float | None = None
    ping_error: str = ""
    port_error: str = ""


@dataclass
class Tier2Result:
    """Result of Tier 2 health checks (SSH/agent)."""

    host: str
    agent_ok: bool
    status: str = ""
    cpu: float | None = None
    memory: float | None = None
    load: list[float] = field(default_factory=list)
    uptime: int | None = None
    error: str = ""


@dataclass
class HealthResult:
    """Combined health check result."""

    host: str
    tier1: Tier1Result | None = None
    tier2: Tier2Result | None = None

    @property
    def status(self) -> HealthStatus:
        """Determine overall health status."""
        if self.tier1 is None and self.tier2 is None:
            return HealthStatus.UNKNOWN

        # Check Tier 1
        if self.tier1 is not None:
            if not self.tier1.port_ok:
                return HealthStatus.UNHEALTHY
            if not self.tier1.ping_ok and (self.tier2 is None or self.tier2.agent_ok):
                # Ping failed but port works - degraded
                return HealthStatus.DEGRADED

        # Check Tier 2 if available
        if self.tier2 is not None and not self.tier2.agent_ok:
            return HealthStatus.DEGRADED

        # All checks passed
        if (
            self.tier1 is not None
            and self.tier1.ping_ok
            and self.tier1.port_ok
            and (self.tier2 is None or self.tier2.agent_ok)
        ):
            return HealthStatus.HEALTHY

        return HealthStatus.UNKNOWN


def check_tier1(
    host: str,
    port: int = 22,
    timeout: int = 10,
) -> Tier1Result:
    """Perform Tier 1 health checks (ping and port).

    Args:
        host: The hostname or IP address.
        port: The port to check (default: 22).
        timeout: Timeout in seconds for each check.

    Returns:
        Tier1Result with ping and port check results.
    """
    # Run ping and port checks in parallel
    with ThreadPoolExecutor(max_workers=2) as executor:
        ping_future = executor.submit(ping_host, host, timeout)
        port_future = executor.submit(check_port, host, port, timeout)

        ping_result = ping_future.result()
        port_result = port_future.result()

    return Tier1Result(
        host=host,
        ping_ok=ping_result.success,
        port_ok=port_result.success,
        latency_ms=ping_result.latency_ms,
        ping_error=ping_result.error,
        port_error=port_result.error,
    )


def check_tier2(
    host: str,
    port: int,
    user: str,
    password: str | None = None,
    key_path: str | None = None,
    timeout: int = 30,
) -> Tier2Result:
    """Perform Tier 2 health checks via SSH.

    Connects to the server and runs `swims status --json` to get
    agent metrics.

    Args:
        host: The hostname or IP address.
        port: The SSH port.
        user: The SSH username.
        password: Optional password.
        key_path: Optional SSH key path.
        timeout: Timeout in seconds.

    Returns:
        Tier2Result with agent status and metrics.
    """
    try:
        conn = SSHConnection(
            host=host,
            port=port,
            user=user,
            password=password,
            key_path=key_path,
            timeout=timeout,
        )

        with conn:
            result = conn.execute("swims status --json")

            if result.exit_code != 0:
                return Tier2Result(
                    host=host,
                    agent_ok=False,
                    error=result.stderr or "Agent not running",
                )

            try:
                data = json.loads(result.stdout)
                return Tier2Result(
                    host=host,
                    agent_ok=True,
                    status=data.get("status", "unknown"),
                    cpu=data.get("cpu"),
                    memory=data.get("memory"),
                    load=data.get("load", []),
                    uptime=data.get("uptime"),
                )
            except json.JSONDecodeError:
                return Tier2Result(
                    host=host,
                    agent_ok=False,
                    error="Invalid JSON response from agent",
                )

    except SSHConnectionError as e:
        return Tier2Result(
            host=host,
            agent_ok=False,
            error=str(e),
        )
    except Exception as e:
        return Tier2Result(
            host=host,
            agent_ok=False,
            error=str(e),
        )


def check_health(
    host: str,
    port: int = 22,
    user: str | None = None,
    password: str | None = None,
    key_path: str | None = None,
    tier1_timeout: int = 10,
    tier2_timeout: int = 30,
) -> HealthResult:
    """Perform comprehensive health check.

    Runs Tier 1 checks (ping, port) and optionally Tier 2 checks
    (SSH/agent) if credentials are provided.

    Args:
        host: The hostname or IP address.
        port: The SSH port (default: 22).
        user: Optional username for Tier 2 checks.
        password: Optional password for Tier 2 checks.
        key_path: Optional SSH key path for Tier 2 checks.
        tier1_timeout: Timeout for Tier 1 checks (default: 10s).
        tier2_timeout: Timeout for Tier 2 checks (default: 30s).

    Returns:
        HealthResult with combined results.
    """
    # Always run Tier 1
    tier1 = check_tier1(host, port, tier1_timeout)

    # Run Tier 2 if we have credentials
    tier2 = None
    if user and (password or key_path):
        tier2 = check_tier2(
            host=host,
            port=port,
            user=user,
            password=password,
            key_path=key_path,
            timeout=tier2_timeout,
        )

    return HealthResult(
        host=host,
        tier1=tier1,
        tier2=tier2,
    )


def check_multiple_hosts(
    hosts: list[tuple[str, int]],
    timeout: int = 10,
    max_workers: int = 10,
) -> list[Tier1Result]:
    """Check multiple hosts in parallel.

    Args:
        hosts: List of (host, port) tuples.
        timeout: Timeout for each check.
        max_workers: Maximum parallel workers.

    Returns:
        List of Tier1Result for each host.
    """
    results = []

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(check_tier1, host, port, timeout): (host, port)
            for host, port in hosts
        }

        for future in as_completed(futures):
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                host, port = futures[future]
                results.append(
                    Tier1Result(
                        host=host,
                        ping_ok=False,
                        port_ok=False,
                        ping_error=str(e),
                        port_error=str(e),
                    )
                )

    return results
