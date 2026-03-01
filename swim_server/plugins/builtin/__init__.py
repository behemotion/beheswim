"""Built-in plugin base classes for common health check patterns.

Provides reusable base classes for:
- HTTPHealthCheck: Check HTTP endpoints
- TCPHealthCheck: Check TCP port availability
- ProcessHealthCheck: Check running processes

Example usage:
    from swim_server.plugins.builtin import HTTPHealthCheck

    class MyServicePlugin(HTTPHealthCheck):
        url = "http://localhost:3000/health"
        name = "my_service"
        version = "1.0.0"
        description = "Checks My Service health"
"""

from swim_server.plugins.builtin.http_check import HTTPHealthCheck
from swim_server.plugins.builtin.process_check import ProcessHealthCheck
from swim_server.plugins.builtin.tcp_check import TCPHealthCheck

__all__ = ["HTTPHealthCheck", "TCPHealthCheck", "ProcessHealthCheck"]
