"""System metrics collection for Swim Server.

Provides functions to collect system metrics:
- CPU usage
- Memory usage
- Load average
- Uptime
- Hostname
"""

from __future__ import annotations

import os
import socket
import time
from typing import Any

import psutil


def get_cpu_percent() -> float:
    """Get current CPU usage percentage.

    Returns:
        CPU usage as a percentage (0-100).
    """
    return psutil.cpu_percent(interval=0.1)


def get_memory_percent() -> float:
    """Get current memory usage percentage.

    Returns:
        Memory usage as a percentage (0-100).
    """
    return psutil.virtual_memory().percent


def get_memory_info() -> dict[str, Any]:
    """Get detailed memory information.

    Returns:
        Dictionary with total_mb, available_mb, and percent.
    """
    mem = psutil.virtual_memory()
    return {
        "total_mb": mem.total // (1024 * 1024),
        "available_mb": mem.available // (1024 * 1024),
        "percent": mem.percent,
    }


def get_load_average() -> list[float]:
    """Get system load averages (1, 5, 15 minutes).

    Returns:
        List of three load average values.
    """
    load = os.getloadavg()
    return list(load)


def get_uptime_seconds() -> int:
    """Get system uptime in seconds.

    Returns:
        Uptime in seconds since boot.
    """
    boot_time = psutil.boot_time()
    return int(time.time() - boot_time)


def get_hostname() -> str:
    """Get system hostname.

    Returns:
        System hostname.
    """
    return socket.gethostname()


def collect_all() -> dict[str, Any]:
    """Collect all system metrics.

    Returns:
        Dictionary containing all metrics.
    """
    mem_info = get_memory_info()

    return {
        "status": "running",
        "hostname": get_hostname(),
        "uptime": get_uptime_seconds(),
        "cpu": get_cpu_percent(),
        "memory": mem_info["percent"],
        "memory_total_mb": mem_info["total_mb"],
        "memory_available_mb": mem_info["available_mb"],
        "load": get_load_average(),
    }
