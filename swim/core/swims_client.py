"""HTTP client for swims server API.

Provides SwimsClient for communicating with the swims HTTP API.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from swim.core.port_verification import PortVerificationResult


class SwimsClientError(Exception):
    """Exception raised for swims client errors."""

    pass


@dataclass
class SwimsClient:
    """HTTP client for swims server API."""

    host: str = "localhost"
    port: int = 8018
    timeout: float = 10.0
    token: str = ""

    @property
    def base_url(self) -> str:
        """Get the base URL for the swims API."""
        return f"http://{self.host}:{self.port}"

    def _request(
        self,
        method: str,
        path: str,
        data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Make an HTTP request to the swims API.

        Args:
            method: HTTP method (GET, POST, etc.).
            path: API path (e.g., "/health").
            data: Request body data for POST requests.

        Returns:
            Parsed JSON response.

        Raises:
            SwimsClientError: If request fails.
        """
        url = f"{self.base_url}{path}"

        if data is not None:
            body = json.dumps(data).encode("utf-8")
            headers = {"Content-Type": "application/json"}
        else:
            body = None
            headers = {}

        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        request = urllib.request.Request(url, data=body, headers=headers, method=method)

        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as e:
            try:
                error_body = json.loads(e.read())
                message = error_body.get("message", str(e))
            except Exception:
                message = str(e)
            raise SwimsClientError(f"HTTP {e.code}: {message}") from e
        except urllib.error.URLError as e:
            raise SwimsClientError(f"Connection failed: {e.reason}") from e
        except TimeoutError:
            raise SwimsClientError("Request timed out") from None
        except Exception as e:
            raise SwimsClientError(f"Request failed: {e}") from e

    def get_health(self, verbose: bool = False) -> dict[str, Any]:
        """Get health status from swims.

        Args:
            verbose: Include detailed plugin info.

        Returns:
            Health response dictionary.
        """
        path = "/health"
        if verbose:
            path += "?verbose=true"
        return self._request("GET", path)

    def list_plugins(self) -> dict[str, Any]:
        """List all loaded plugins.

        Returns:
            Plugins list response.
        """
        return self._request("GET", "/plugins")

    def get_plugin(self, name: str) -> dict[str, Any]:
        """Get plugin details.

        Args:
            name: Plugin name.

        Returns:
            Plugin details.
        """
        return self._request("GET", f"/plugins/{name}")

    def list_commands(self) -> dict[str, Any]:
        """List all available commands.

        Returns:
            Commands list response.
        """
        return self._request("GET", "/commands")

    def execute_command(
        self,
        plugin: str,
        command: str,
        args: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute a plugin command.

        Args:
            plugin: Plugin name.
            command: Command name.
            args: Command arguments.

        Returns:
            Command result.
        """
        data = {"plugin": plugin, "command": command}
        if args:
            data["args"] = args
        return self._request("POST", "/execute", data)

    def reload_plugins(self) -> dict[str, Any]:
        """Reload all plugins.

        Returns:
            Reload result.
        """
        return self._request("POST", "/reload")

    def is_running(self) -> bool:
        """Check if swims is running.

        Returns:
            True if swims is reachable.
        """
        try:
            self.get_health()
            return True
        except SwimsClientError:
            return False


def diagnose_connection_error(
    host: str,
    port: int,
    verification: PortVerificationResult | None = None,
) -> str:
    """Generate helpful error message for connection failures."""
    if verification is None or not verification.verified:
        return f"Cannot connect to swims on {host}:{port}\nUnable to verify server config via SSH."

    if verification.ports_match:
        return (
            f"swims service not running on {host}\n"
            f"The server is configured for port {port}, but the service is not responding.\n"
            f"Run 'swims start' on the server to start the daemon."
        )
    else:
        return (
            f"Port mismatch on {host}\n"
            f"  Client configured: {verification.client_port}\n"
            f"  Server configured: {verification.server_port}\n"
            f"Update your config: swim config set servers.<alias>.swims_port {verification.server_port}"
        )
