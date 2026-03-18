"""Version command for Swim CLI."""

from __future__ import annotations

import click

from swim import __version__
from swim.ui import success


@click.command("version")
def version_cmd() -> None:
    """Show swim client version."""
    success(f"swim version {__version__}")
