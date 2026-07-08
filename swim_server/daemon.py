"""Daemon management for Swim Server.

Provides functions to manage the swim_server daemon:
- Start/stop/status
- PID file management
- Foreground mode
- HTTP API server with plugin system
"""

from __future__ import annotations

import contextlib
import logging
import os
import signal
import time
from pathlib import Path
from typing import Any

import psutil

from swim_server.api.server import SwimsHTTPServer, create_server, run_server
from swim_server.plugins.registry import PluginRegistry

logger = logging.getLogger(__name__)

# Global registry reference for signal handler
_registry: PluginRegistry | None = None
_server: SwimsHTTPServer | None = None


class DaemonError(Exception):
    """Exception raised for daemon-related errors."""

    pass


def get_default_pid_path() -> Path:
    """Get the default PID file path.

    Returns:
        Path to the PID file.
    """
    # Use /tmp for simplicity, could use /var/run with proper permissions
    return Path("/tmp/swims.pid")


def write_pid_file(pid_file: Path, pid: int) -> None:
    """Write PID to file.

    Args:
        pid_file: Path to the PID file.
        pid: Process ID to write.
    """
    pid_file.write_text(str(pid))


def read_pid_file(pid_file: Path) -> int | None:
    """Read PID from file.

    Args:
        pid_file: Path to the PID file.

    Returns:
        Process ID if file exists, None otherwise.
    """
    if not pid_file.exists():
        return None

    try:
        return int(pid_file.read_text().strip())
    except (ValueError, OSError):
        return None


def remove_pid_file(pid_file: Path) -> None:
    """Remove PID file.

    Args:
        pid_file: Path to the PID file.
    """
    if pid_file.exists():
        pid_file.unlink()


def is_running(pid_file: Path) -> bool:
    """Check if daemon is running.

    Args:
        pid_file: Path to the PID file.

    Returns:
        True if daemon is running, False otherwise.
    """
    pid = read_pid_file(pid_file)
    if pid is None:
        return False

    return psutil.pid_exists(pid)


def get_status(pid_file: Path) -> dict[str, Any]:
    """Get daemon status.

    Args:
        pid_file: Path to the PID file.

    Returns:
        Dictionary with running status and PID.
    """
    pid = read_pid_file(pid_file)
    running = pid is not None and psutil.pid_exists(pid)

    return {
        "running": running,
        "pid": pid if running else None,
    }


def _sighup_handler(signum: int, frame: Any) -> None:
    """Handle SIGHUP signal for hot-reload.

    Args:
        signum: Signal number.
        frame: Current stack frame.
    """
    global _registry
    if _registry is not None:
        logger.info("Received SIGHUP, reloading plugins")
        loaded, errors = _registry.reload_all()
        logger.info(f"Reload complete: {loaded} loaded, {errors} errors")


def get_plugin_dir() -> Path:
    """Get the plugin directory path.

    Returns:
        Path to the plugin directory.
    """
    home = Path(os.environ.get("HOME", "~")).expanduser()
    return home / ".config" / "swim" / "plugins"


def get_config_port() -> int:
    """Get the configured server port.

    Returns:
        Port number from config or default 8018.
    """
    # Try to load from config
    try:
        from swim.core.config import load_config

        config = load_config()
        return config.settings.swims.port
    except Exception:
        return 8018


def run_status_loop() -> None:
    """Run the main status loop.

    This is the main loop that keeps the daemon running.
    In a real implementation, this would handle requests.
    """
    while True:
        time.sleep(1)


def start_foreground(
    pid_file: Path,
    host: str = "0.0.0.0",
    port: int | None = None,
) -> None:
    """Start daemon in foreground mode with HTTP server.

    Args:
        pid_file: Path to the PID file.
        host: Host address to bind to.
        port: Port number to listen on (uses config if None).

    Raises:
        DaemonError: If daemon is already running.
    """
    global _registry, _server

    if is_running(pid_file):
        raise DaemonError("Daemon is already running")

    # Determine port
    if port is None:
        port = get_config_port()

    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # Load config for plugin settings
    try:
        from swim.core.config import load_config

        config = load_config()
        plugins_config = config.plugins
        plugin_timeout = config.settings.swims.plugin_timeout
        command_timeout = config.settings.swims.command_timeout
    except Exception as e:
        logger.warning(f"Failed to load config, using defaults: {e}")
        config = None
        plugins_config = {}
        plugin_timeout = 5.0
        command_timeout = 30.0

    # Initialize plugin registry
    plugin_dir = get_plugin_dir()
    plugin_dir.mkdir(parents=True, exist_ok=True)

    _registry = PluginRegistry(
        plugin_dir=plugin_dir,
        plugins_config=plugins_config,
        plugin_timeout=plugin_timeout,
        command_timeout=command_timeout,
        require_manifest=True,
    )
    loaded, errors = _registry.reload_all()
    logger.info(f"Initial plugin load: {loaded} loaded, {errors} errors")

    # Setup SIGHUP handler for hot-reload
    signal.signal(signal.SIGHUP, _sighup_handler)

    # Create and start HTTP server with TLS support
    _token = config.settings.swims.token if config is not None else ""
    _max_rpm = (
        config.settings.swims.max_requests_per_minute if config is not None else 0
    )
    _tls_cert = config.settings.swims.tls_cert if config is not None else None
    _tls_key = config.settings.swims.tls_key if config is not None else None
    _server = create_server(
        host,
        port,
        _registry,
        token=_token,
        max_requests_per_minute=_max_rpm,
        cert_file=_tls_cert,
        key_file=_tls_key,
    )

    # Write PID file
    write_pid_file(pid_file, os.getpid())

    logger.info(f"Swims daemon starting on {host}:{port}")

    try:
        run_server(_server)
    except KeyboardInterrupt:
        logger.info("Shutdown requested")
    finally:
        if _registry:
            _registry.shutdown()
        remove_pid_file(pid_file)
        logger.info("Swims daemon stopped")


def stop(pid_file: Path) -> None:
    """Stop the daemon.

    Args:
        pid_file: Path to the PID file.

    Raises:
        DaemonError: If daemon is not running.
    """
    pid = read_pid_file(pid_file)

    if pid is None or not psutil.pid_exists(pid):
        remove_pid_file(pid_file)  # Clean up stale PID file
        raise DaemonError("Daemon is not running")

    # Send SIGTERM to the process
    proc = psutil.Process(pid)
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except psutil.NoSuchProcess:
        pass
    except psutil.TimeoutExpired:
        # Force kill if it doesn't terminate
        with contextlib.suppress(psutil.NoSuchProcess):
            proc.kill()

    remove_pid_file(pid_file)
