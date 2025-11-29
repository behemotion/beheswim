"""Swim Server Agent CLI entry point."""

from __future__ import annotations

import click

from swim_server import __version__
from swim_server.cli import register_commands


@click.group(invoke_without_command=True)
@click.option("--version", is_flag=True, help="Show version and exit.")
@click.pass_context
def cli(ctx: click.Context, version: bool) -> None:
    """Swim Server Agent - Server-side metrics collection and health monitoring."""
    if version:
        click.echo(f"swims {__version__}")
        ctx.exit(0)

    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


# Register all commands
register_commands(cli)


def main() -> None:
    """Main entry point for the swims CLI."""
    cli()


if __name__ == "__main__":
    main()
