"""HTTP Health Check base class for plugins.

Provides a reusable base class for plugins that check HTTP endpoints.
"""

from __future__ import annotations

import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from swim_server.plugins.base import HealthCheckResult, HealthStatus


@dataclass
class HTTPHealthCheck:
    """Base class for HTTP health check plugins.

    Subclass this to create a plugin that checks an HTTP endpoint.
    Override the url property or set it in __post_init__.

    Example:
        class MyServicePlugin(HTTPHealthCheck):
            url = "http://localhost:3000/health"
            name = "my_service"
            version = "1.0.0"
            description = "Checks My Service health"

            def validate_response(self, data: dict) -> bool:
                return data.get("status") == "ok"
    """

    # Override these in subclass or set in __post_init__
    url: str = ""
    name: str = "http_check"
    version: str = "1.0.0"
    description: str = "HTTP health check"

    # Configuration
    timeout: float = 5.0
    expected_status: int = 200
    expected_content: str | None = None
    headers: dict[str, str] = field(default_factory=dict)

    def health_check(self) -> HealthCheckResult:
        """Perform HTTP health check.

        Returns:
            HealthCheckResult with status and optional metrics.
        """
        if not self.url:
            return HealthCheckResult(
                status=HealthStatus.ERROR,
                message="No URL configured for HTTP health check",
            )

        try:
            request = urllib.request.Request(self.url, headers=self.headers)
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                status_code = response.status
                content = response.read().decode("utf-8")

                # Check status code
                if status_code != self.expected_status:
                    return HealthCheckResult(
                        status=HealthStatus.UNHEALTHY,
                        message=f"Expected status {self.expected_status}, got {status_code}",
                        metrics={"status_code": status_code},
                    )

                # Check content if specified
                if self.expected_content and self.expected_content not in content:
                    return HealthCheckResult(
                        status=HealthStatus.UNHEALTHY,
                        message=f"Expected content '{self.expected_content}' not found",
                        metrics={"status_code": status_code},
                    )

                # Custom validation
                if not self.validate_response(content):
                    return HealthCheckResult(
                        status=HealthStatus.UNHEALTHY,
                        message="Response validation failed",
                        metrics={"status_code": status_code},
                    )

                return HealthCheckResult(
                    status=HealthStatus.HEALTHY,
                    message=f"HTTP {self.url} is healthy",
                    metrics={
                        "status_code": status_code,
                        "content_length": len(content),
                    },
                )

        except urllib.error.HTTPError as e:
            return HealthCheckResult(
                status=HealthStatus.UNHEALTHY,
                message=f"HTTP error: {e.code} {e.reason}",
                metrics={"status_code": e.code},
            )
        except urllib.error.URLError as e:
            return HealthCheckResult(
                status=HealthStatus.UNHEALTHY,
                message=f"Connection failed: {e.reason}",
            )
        except TimeoutError:
            return HealthCheckResult(
                status=HealthStatus.TIMEOUT,
                message=f"Request to {self.url} timed out",
            )
        except Exception as e:
            return HealthCheckResult(
                status=HealthStatus.ERROR,
                message=f"HTTP check error: {e}",
            )

    def validate_response(self, content: str) -> bool:
        """Validate the response content.

        Override this method to add custom validation logic.

        Args:
            content: Response body as string.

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
