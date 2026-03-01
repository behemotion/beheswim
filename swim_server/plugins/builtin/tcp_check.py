"""TCP Health Check base class for plugins.

Provides a reusable base class for plugins that check TCP ports.
"""

from __future__ import annotations

import socket
from dataclasses import dataclass
from typing import Any

from swim_server.plugins.base import HealthCheckResult, HealthStatus


@dataclass
class TCPHealthCheck:
    """Base class for TCP health check plugins.

    Subclass this to create a plugin that checks a TCP port.

    Example:
        class RedisPlugin(TCPHealthCheck):
            host = "localhost"
            port = 6379
            name = "redis"
            version = "1.0.0"
            description = "Checks Redis connectivity"
    """

    # Override these in subclass or set in __post_init__
    host: str = "localhost"
    port: int = 0
    name: str = "tcp_check"
    version: str = "1.0.0"
    description: str = "TCP port health check"

    # Configuration
    timeout: float = 5.0
    send_data: bytes | None = None
    expect_response: bool = False

    def health_check(self) -> HealthCheckResult:
        """Perform TCP health check.

        Returns:
            HealthCheckResult with status and optional metrics.
        """
        if self.port == 0:
            return HealthCheckResult(
                status=HealthStatus.ERROR,
                message="No port configured for TCP health check",
            )

        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(self.timeout)

            try:
                # Connect to the port
                sock.connect((self.host, self.port))

                # Send data if specified
                if self.send_data:
                    sock.sendall(self.send_data)

                # Read response if expected
                response = None
                if self.expect_response:
                    response = sock.recv(1024)

                # Validate response if we got one
                if response is not None and not self.validate_response(response):
                    return HealthCheckResult(
                        status=HealthStatus.UNHEALTHY,
                        message="Response validation failed",
                        metrics={"port": self.port, "response_size": len(response)},
                    )

                return HealthCheckResult(
                    status=HealthStatus.HEALTHY,
                    message=f"TCP {self.host}:{self.port} is reachable",
                    metrics={"port": self.port},
                )

            finally:
                sock.close()

        except TimeoutError:
            return HealthCheckResult(
                status=HealthStatus.TIMEOUT,
                message=f"Connection to {self.host}:{self.port} timed out",
                metrics={"port": self.port},
            )
        except ConnectionRefusedError:
            return HealthCheckResult(
                status=HealthStatus.UNHEALTHY,
                message=f"Connection refused on {self.host}:{self.port}",
                metrics={"port": self.port},
            )
        except OSError as e:
            return HealthCheckResult(
                status=HealthStatus.UNHEALTHY,
                message=f"TCP check failed: {e}",
                metrics={"port": self.port},
            )
        except Exception as e:
            return HealthCheckResult(
                status=HealthStatus.ERROR,
                message=f"TCP check error: {e}",
                metrics={"port": self.port},
            )

    def validate_response(self, data: bytes) -> bool:
        """Validate the response data.

        Override this method to add custom validation logic.

        Args:
            data: Response bytes received from server.

        Returns:
            True if response is valid, False otherwise.
        """
        return True

    def get_plugin_meta(self) -> dict[str, Any]:
        """Get plugin metadata.

        Returns:
            Dictionary with plugin metadata.
        """
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
        }
