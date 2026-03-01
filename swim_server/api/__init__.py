"""HTTP API layer for swim_server.

Provides REST endpoints for health checks, plugin discovery, and command execution.
"""

from swim_server.api.routes import SwimsRequestHandler
from swim_server.api.server import SwimsHTTPServer

__all__ = [
    "SwimsHTTPServer",
    "SwimsRequestHandler",
]
