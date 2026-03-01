"""HTTP server for swims API.

Provides a threaded HTTP server based on Python's stdlib http.server.
Designed to be lightweight per constitution NFR-004.
"""

from __future__ import annotations

import logging
import socket
import threading
from collections import deque
from http.server import ThreadingHTTPServer
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from swim_server.api.routes import SwimsRequestHandler
    from swim_server.plugins.registry import PluginRegistry

logger = logging.getLogger(__name__)


class SwimsHTTPServer(ThreadingHTTPServer):
    """Threaded HTTP server for swims API.

    Extends ThreadingHTTPServer to add plugin registry access
    and configuration.
    """

    def __init__(
        self,
        server_address: tuple[str, int],
        request_handler_class: type[SwimsRequestHandler],
        registry: PluginRegistry,
        token: str = "",
        max_requests_per_minute: int = 0,
    ) -> None:
        """Initialize the server.

        Args:
            server_address: Tuple of (host, port).
            request_handler_class: Handler class for requests.
            registry: Plugin registry instance.
            token: Optional bearer token for auth (empty = disabled).
            max_requests_per_minute: Max requests per IP per minute (0 = disabled).
        """
        self.registry = registry
        self.token = token
        self.max_requests_per_minute = max_requests_per_minute
        self._rate_limit_counts: dict[str, deque] = {}
        self._rate_lock = threading.Lock()
        self.allow_reuse_address = True
        super().__init__(server_address, request_handler_class)

    def server_bind(self) -> None:
        """Bind the server socket with address reuse."""
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        super().server_bind()


def create_server(
    host: str,
    port: int,
    registry: PluginRegistry,
    token: str = "",
    max_requests_per_minute: int = 0,
) -> SwimsHTTPServer:
    """Create and configure the HTTP server.

    Args:
        host: Host address to bind to.
        port: Port number to listen on.
        registry: Plugin registry instance.
        token: Optional bearer token for auth (empty = disabled).
        max_requests_per_minute: Max requests per IP per minute (0 = disabled).

    Returns:
        Configured SwimsHTTPServer instance.
    """
    # Import here to avoid circular imports
    from swim_server.api.routes import SwimsRequestHandler

    server_address = (host, port)
    server = SwimsHTTPServer(server_address, SwimsRequestHandler, registry, token=token, max_requests_per_minute=max_requests_per_minute)
    logger.info(f"Created HTTP server on {host}:{port}")
    return server


def run_server(server: SwimsHTTPServer) -> None:
    """Run the HTTP server forever.

    Args:
        server: The server instance to run.
    """
    host, port = server.server_address
    logger.info(f"Starting HTTP server on {host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Server shutdown requested")
    finally:
        server.shutdown()
        server.server_close()
        logger.info("Server stopped")
