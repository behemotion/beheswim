"""HTTP request routing for swims API.

Implements the REST endpoints defined in the OpenAPI spec:
- GET /health - Health check with optional verbose mode
- GET /plugins - List all plugins
- GET /plugins/{name} - Get plugin details
- GET /plugins/{name}/commands - List plugin commands
- GET /commands - List all commands
- POST /execute - Execute a command
- POST /reload - Hot-reload plugins
"""

from __future__ import annotations

import json
import logging
import platform
import time
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qs, urlparse

from swim_server.api.schemas import ExecuteRequest, ReloadResponse
from swim_server.plugins.base import HealthStatus

if TYPE_CHECKING:
    from swim_server.api.server import SwimsHTTPServer

logger = logging.getLogger(__name__)


class SwimsRequestHandler(BaseHTTPRequestHandler):
    """HTTP request handler for swims API.

    Routes requests to appropriate handlers based on path.
    """

    server: SwimsHTTPServer

    # Disable default logging to stderr
    def log_message(self, format: str, *args: Any) -> None:
        logger.debug(format, *args)

    def do_GET(self) -> None:
        """Handle GET requests."""
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path == "/health":
            if not self._check_rate_limit():
                self._send_error(429, "rate_limited", "Too many requests")
                return
            self._handle_health(query)
        elif not self._check_auth():
            self._send_unauthorized()
        elif not self._check_rate_limit():
            self._send_error(429, "rate_limited", "Too many requests")
        elif path == "/plugins":
            self._handle_list_plugins()
        elif path.startswith("/plugins/") and path.endswith("/commands"):
            # /plugins/{name}/commands
            plugin_name = path[9:-9]  # Remove "/plugins/" and "/commands"
            self._handle_plugin_commands(plugin_name)
        elif path.startswith("/plugins/"):
            # /plugins/{name}
            plugin_name = path[9:]
            self._handle_get_plugin(plugin_name)
        elif path == "/commands":
            self._handle_list_all_commands()
        else:
            self._send_error(404, "not_found", f"Path not found: {path}")

    def do_POST(self) -> None:
        """Handle POST requests."""
        parsed = urlparse(self.path)
        path = parsed.path

        if not self._check_auth():
            self._send_unauthorized()
        elif not self._check_rate_limit():
            self._send_error(429, "rate_limited", "Too many requests")
        elif path == "/execute":
            self._handle_execute()
        elif path == "/reload":
            self._handle_reload()
        else:
            self._send_error(404, "not_found", f"Path not found: {path}")

    def _handle_health(self, query: dict[str, list[str]]) -> None:
        """Handle GET /health endpoint."""
        verbose = query.get("verbose", ["false"])[0].lower() == "true"
        registry = self.server.registry

        # Collect system metrics
        try:
            import psutil

            cpu_percent = psutil.cpu_percent(interval=0.1)
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            load_avg = list(psutil.getloadavg())
            uptime = int(time.time() - psutil.boot_time())
        except Exception:
            cpu_percent = 0.0
            memory_percent = 0.0
            load_avg = [0.0, 0.0, 0.0]
            uptime = 0

        # Collect plugin health results (all checks run in parallel)
        overall_status = HealthStatus.HEALTHY
        plugins_health = []

        for plugin, result in registry.run_all_health_checks():
            plugin_health: dict[str, Any] = {
                "name": plugin.meta.name,
                "status": result.status.value,
            }

            if verbose:
                plugin_health["version"] = plugin.meta.version
                plugin_health["message"] = result.message
                plugin_health["duration_ms"] = result.duration_ms
                plugin_health["metrics"] = result.metrics
                plugin_health["warnings"] = result.warnings
            else:
                if result.message:
                    plugin_health["message"] = result.message
                if result.metrics:
                    plugin_health["metrics"] = result.metrics

            plugins_health.append(plugin_health)

            # Update overall status
            if result.status in (HealthStatus.UNHEALTHY, HealthStatus.ERROR):
                overall_status = HealthStatus.UNHEALTHY
            elif result.status == HealthStatus.DEGRADED and overall_status == HealthStatus.HEALTHY:
                overall_status = HealthStatus.DEGRADED

        response: dict[str, Any] = {
            "status": overall_status.value,
            "message": self._get_status_message(overall_status),
            "timestamp": datetime.now(UTC).isoformat(),
        }

        if registry.load_errors:
            response["status"] = HealthStatus.UNHEALTHY.value
            response["message"] = (
                f"{len(registry.load_errors)} plugin(s) failed to load"
            )
            response["load_errors"] = [
                {"file": str(path), "error": err}
                for path, err in registry.load_errors
            ]

        if verbose or plugins_health:
            response["plugins"] = plugins_health

        if verbose:
            response["system"] = {
                "hostname": platform.node(),
                "uptime": uptime,
                "cpu": cpu_percent,
                "memory": memory_percent,
                "load": load_avg,
            }

        self._send_json(response)

    def _handle_list_plugins(self) -> None:
        """Handle GET /plugins endpoint."""
        registry = self.server.registry
        plugins = [plugin.to_summary() for plugin in registry.list_plugins()]
        self._send_json({"plugins": plugins})

    def _handle_get_plugin(self, plugin_name: str) -> None:
        """Handle GET /plugins/{name} endpoint."""
        registry = self.server.registry
        plugin = registry.get(plugin_name)

        if plugin is None:
            self._send_error(404, "plugin_not_found", f"Plugin not found: {plugin_name}")
            return

        self._send_json(plugin.to_dict())

    def _handle_plugin_commands(self, plugin_name: str) -> None:
        """Handle GET /plugins/{name}/commands endpoint."""
        registry = self.server.registry
        plugin = registry.get(plugin_name)

        if plugin is None:
            self._send_error(404, "plugin_not_found", f"Plugin not found: {plugin_name}")
            return

        commands = [cmd.to_dict() for cmd in plugin.commands.values()]
        self._send_json({"plugin": plugin_name, "commands": commands})

    def _handle_list_all_commands(self) -> None:
        """Handle GET /commands endpoint."""
        registry = self.server.registry
        commands = registry.get_all_commands()
        self._send_json({"commands": commands})

    def _handle_execute(self) -> None:
        """Handle POST /execute endpoint."""
        try:
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length)
            data = json.loads(body) if body else {}
        except json.JSONDecodeError as e:
            self._send_error(400, "invalid_json", f"Invalid JSON: {e}")
            return

        try:
            request = ExecuteRequest.from_dict(data)
        except ValueError as e:
            self._send_error(400, "missing_field", str(e))
            return

        registry = self.server.registry
        result = registry.execute_command(request.plugin, request.command, request.args)

        if not result.success:
            # Determine appropriate status code
            if "not found" in result.message.lower():
                status_code = 404
            elif "timed out" in result.message.lower():
                status_code = 408
            elif "Missing" in result.message or "must be" in result.message:
                status_code = 400
            else:
                status_code = 500

            self._send_json(result.to_dict(), status_code)
        else:
            self._send_json(result.to_dict())

    def _handle_reload(self) -> None:
        """Handle POST /reload endpoint."""
        registry = self.server.registry
        loaded, failed = registry.reload_all()

        errors = (
            [{"file": str(path), "error": err} for path, err in registry.load_errors]
            if registry.load_errors
            else None
        )
        response = ReloadResponse(
            success=failed == 0,
            loaded_count=loaded,
            failed_count=failed,
            errors=errors,
        )
        self._send_json(response.to_dict())

    def _check_rate_limit(self) -> bool:
        """Return True if request is within rate limit. Always True when limit is 0."""
        import time
        from collections import deque
        limit = self.server.max_requests_per_minute
        if limit <= 0:
            return True

        ip = self.client_address[0]
        now = time.monotonic()
        window = 60.0

        with self.server._rate_lock:
            counts = self.server._rate_limit_counts
            if ip not in counts:
                counts[ip] = deque()
            q = counts[ip]
            # Remove timestamps outside the 60s window
            while q and now - q[0] > window:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True

    def _check_auth(self) -> bool:
        """Return True if request is authorized.

        Auth is disabled when server.token is empty.
        """
        token = self.server.token
        if not token:
            return True
        auth = self.headers.get("Authorization", "")
        return auth == f"Bearer {token}"

    def _send_unauthorized(self) -> None:
        self._send_error(401, "unauthorized", "Valid Authorization: Bearer <token> required")

    def _send_json(self, data: dict[str, Any], status: int = 200) -> None:
        """Send JSON response.

        Args:
            data: Data to serialize as JSON.
            status: HTTP status code.
        """
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_error(self, status: int, error_code: str, message: str) -> None:
        """Send error response.

        Args:
            status: HTTP status code.
            error_code: Error code string.
            message: Error message.
        """
        self._send_json({"error": error_code, "message": message}, status)

    def _get_status_message(self, status: HealthStatus) -> str:
        """Get human-readable status message.

        Args:
            status: Health status.

        Returns:
            Status message.
        """
        messages = {
            HealthStatus.HEALTHY: "All systems operational",
            HealthStatus.UNHEALTHY: "One or more components are unhealthy",
            HealthStatus.DEGRADED: "System is operating in degraded mode",
            HealthStatus.TIMEOUT: "Health check timed out",
            HealthStatus.ERROR: "Health check error",
        }
        return messages.get(status, "Unknown status")
