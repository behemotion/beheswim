"""Network validation for Swim.

Provides functions to validate server connectivity:
- Ping checks (ICMP)
- Port checks (TCP)
- Address/port/alias validation
"""

from __future__ import annotations

import ipaddress
import re
import socket
import subprocess
import sys
from dataclasses import dataclass


@dataclass
class PingResult:
    """Result of a ping operation."""

    host: str
    success: bool
    latency_ms: float | None = None
    error: str = ""


@dataclass
class PortResult:
    """Result of a port check operation."""

    host: str
    port: int
    success: bool
    error: str = ""


@dataclass
class ServerValidation:
    """Combined validation result for a server."""

    host: str
    port: int
    ping_ok: bool
    port_ok: bool
    ping_result: PingResult | None = None
    port_result: PortResult | None = None


def ping_host(host: str, timeout: int = 3) -> PingResult:
    """Ping a host to check if it's reachable.

    Uses the system ping command with a single packet.

    Args:
        host: The hostname or IP address to ping.
        timeout: Timeout in seconds.

    Returns:
        PingResult with success status.
    """
    # Determine ping command based on platform
    if sys.platform == "darwin":
        cmd = ["ping", "-c", "1", "-W", str(timeout * 1000), host]
    else:
        cmd = ["ping", "-c", "1", "-W", str(timeout), host]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout + 1,
        )
        return PingResult(
            host=host,
            success=result.returncode == 0,
            error="" if result.returncode == 0 else "Host unreachable",
        )
    except subprocess.TimeoutExpired:
        return PingResult(
            host=host,
            success=False,
            error="Ping timeout",
        )
    except Exception as e:
        return PingResult(
            host=host,
            success=False,
            error=str(e),
        )


def check_port(host: str, port: int, timeout: int = 5) -> PortResult:
    """Check if a TCP port is open on a host.

    Args:
        host: The hostname or IP address.
        port: The port number to check.
        timeout: Connection timeout in seconds.

    Returns:
        PortResult with success status.
    """
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return PortResult(
                host=host,
                port=port,
                success=True,
            )
    except ConnectionRefusedError:
        return PortResult(
            host=host,
            port=port,
            success=False,
            error="Connection refused",
        )
    except TimeoutError:
        return PortResult(
            host=host,
            port=port,
            success=False,
            error="Connection timeout",
        )
    except OSError as e:
        return PortResult(
            host=host,
            port=port,
            success=False,
            error=str(e),
        )


def validate_server(host: str, port: int = 22) -> ServerValidation:
    """Validate server connectivity with ping and port check.

    Args:
        host: The hostname or IP address.
        port: The port to check (default: 22 for SSH).

    Returns:
        ServerValidation with combined results.
    """
    ping_result = ping_host(host)
    port_result = check_port(host, port)

    return ServerValidation(
        host=host,
        port=port,
        ping_ok=ping_result.success,
        port_ok=port_result.success,
        ping_result=ping_result,
        port_result=port_result,
    )


def is_valid_address(address: str) -> bool:
    """Validate an address (IP or hostname).

    Args:
        address: The address to validate.

    Returns:
        True if the address is valid.
    """
    if not address or not address.strip():
        return False

    address = address.strip()

    # Try to parse as IP address
    try:
        ipaddress.ip_address(address)
        return True
    except ValueError:
        pass

    # Validate as hostname
    # Hostname rules:
    # - Can contain alphanumeric characters, hyphens, and dots
    # - Cannot start or end with hyphen or dot
    # - Cannot have consecutive dots
    hostname_pattern = r"^[a-zA-Z0-9]([a-zA-Z0-9\-]*[a-zA-Z0-9])?(\.[a-zA-Z0-9]([a-zA-Z0-9\-]*[a-zA-Z0-9])?)*$"

    if re.match(hostname_pattern, address):
        return True

    # Single word hostname (no dots)
    return bool(
        re.match(r"^[a-zA-Z0-9][a-zA-Z0-9\-]*[a-zA-Z0-9]$", address)
        or re.match(r"^[a-zA-Z0-9]$", address)
    )


def is_valid_port(port: int) -> bool:
    """Validate a port number.

    Args:
        port: The port number to validate.

    Returns:
        True if the port is valid (1-65535).
    """
    return 1 <= port <= 65535


def is_valid_alias(alias: str) -> bool:
    """Validate a server alias.

    Alias rules per data-model.md:
    - 1-64 characters
    - Alphanumeric, hyphens, underscores
    - Must start with alphanumeric

    Args:
        alias: The alias to validate.

    Returns:
        True if the alias is valid.
    """
    if not alias or not alias.strip():
        return False

    alias = alias.strip()

    if len(alias) > 64:
        return False

    # Must start with alphanumeric, can contain alphanumeric, hyphens, underscores
    pattern = r"^[a-zA-Z0-9][a-zA-Z0-9_\-]*$"
    return bool(re.match(pattern, alias))
