"""Swim - Server management CLI with SSH connection management and health monitoring."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("beheswim")
except PackageNotFoundError:
    __version__ = "0.3.1"

__all__ = ["__version__"]
