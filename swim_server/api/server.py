"""HTTP server for swims API.

Provides a threaded HTTP server based on Python's stdlib http.server.
Designed to be lightweight per constitution NFR-004.
Supports optional TLS for encrypted communication.
"""

from __future__ import annotations

import logging
import socket
import ssl
import threading
from collections import deque
from http.server import ThreadingHTTPServer
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from swim_server.api.routes import SwimsRequestHandler
    from swim_server.plugins.registry import PluginRegistry

logger = logging.getLogger(__name__)


class SwimsHTTPServer(ThreadingHTTPServer):
    """Threaded HTTP server for swims API with optional TLS support.

    Extends ThreadingHTTPServer to add plugin registry access,
    configuration, and optional TLS encryption.
    """

    def __init__(
        self,
        server_address: tuple[str, int],
        request_handler_class: type[SwimsRequestHandler],
        registry: PluginRegistry,
        token: str = "",
        max_requests_per_minute: int = 0,
        cert_file: str | None = None,
        key_file: str | None = None,
    ) -> None:
        """Initialize the server.

        Args:
            server_address: Tuple of (host, port).
            request_handler_class: Handler class for requests.
            registry: Plugin registry instance.
            token: Optional bearer token for auth (empty = disabled).
            max_requests_per_minute: Max requests per IP per minute (0 = disabled).
            cert_file: Optional path to TLS certificate file.
            key_file: Optional path to TLS private key file.
        """
        self.registry = registry
        self.token = token
        self.max_requests_per_minute = max_requests_per_minute
        self.cert_file = cert_file
        self.key_file = key_file
        self._rate_limit_counts: dict[str, deque] = {}
        self._rate_lock = threading.Lock()
        self.allow_reuse_address = True
        super().__init__(server_address, request_handler_class)

    def server_bind(self) -> None:
        """Bind the server socket with address reuse and optional TLS wrapping."""
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        super().server_bind()

        # Wrap with SSL if certificate and key are provided
        if self.cert_file and self.key_file:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(self.cert_file, self.key_file)
            self.socket = context.wrap_socket(self.socket, server_side=True)
            logger.info("TLS enabled with cert: %s", self.cert_file)


def create_server(
    host: str,
    port: int,
    registry: PluginRegistry,
    token: str = "",
    max_requests_per_minute: int = 0,
    cert_file: str | None = None,
    key_file: str | None = None,
) -> SwimsHTTPServer:
    """Create and configure the HTTP server.

    Args:
        host: Host address to bind to.
        port: Port number to listen on.
        registry: Plugin registry instance.
        token: Optional bearer token for auth (empty = disabled).
        max_requests_per_minute: Max requests per IP per minute (0 = disabled).
        cert_file: Optional path to TLS certificate file.
        key_file: Optional path to TLS private key file.

    Returns:
        Configured SwimsHTTPServer instance.
    """
    # Import here to avoid circular imports
    from swim_server.api.routes import SwimsRequestHandler

    server_address = (host, port)
    server = SwimsHTTPServer(
        server_address,
        SwimsRequestHandler,
        registry,
        token=token,
        max_requests_per_minute=max_requests_per_minute,
        cert_file=cert_file,
        key_file=key_file,
    )
    logger.info(
        "Created HTTP server on %s:%d with TLS=%s", host, port, cert_file is not None
    )
    return server


def run_server(server: SwimsHTTPServer) -> None:
    """Run the HTTP server forever.

    Args:
        server: The server instance to run.
    """
    server_addr = server.server_address
    host = server_addr[0] if isinstance(server_addr, tuple) else str(server_addr)
    port = server_addr[1] if isinstance(server_addr, tuple) else 0
    logger.info("Starting HTTP server on %s:%d", host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Server shutdown requested")
    finally:
        server.shutdown()
        server.server_close()
        logger.info("Server stopped")
