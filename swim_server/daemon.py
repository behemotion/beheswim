"""Daemon management for Swim Server.

Provides functions to manage the swim_server daemon:
- Start/stop/status
- PID file management
- Foreground mode
"""

from __future__ import annotations

import contextlib
import os
import time
from pathlib import Path
from typing import Any

import psutil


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


def run_status_loop() -> None:
    """Run the main status loop.

    This is the main loop that keeps the daemon running.
    In a real implementation, this would handle requests.
    """
    while True:
        time.sleep(1)


def start_foreground(pid_file: Path) -> None:
    """Start daemon in foreground mode.

    Args:
        pid_file: Path to the PID file.

    Raises:
        DaemonError: If daemon is already running.
    """
    if is_running(pid_file):
        raise DaemonError("Daemon is already running")

    # Write PID file
    write_pid_file(pid_file, os.getpid())

    try:
        run_status_loop()
    finally:
        remove_pid_file(pid_file)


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
    try:
        proc = psutil.Process(pid)
        proc.terminate()
        proc.wait(timeout=5)
    except psutil.NoSuchProcess:
        pass
    except psutil.TimeoutExpired:
        # Force kill if it doesn't terminate
        with contextlib.suppress(psutil.NoSuchProcess):
            proc.kill()

    remove_pid_file(pid_file)
