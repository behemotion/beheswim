"""Swim Server Agent - Server-side metrics collection and health monitoring."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("swim")
except PackageNotFoundError:
    __version__ = "0.1.0"

__all__ = ["__version__"]
