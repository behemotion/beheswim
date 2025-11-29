"""Swim CLI entry point."""

from __future__ import annotations

import click

from swim import __version__
from swim.commands import register_commands


class SwimGroup(click.Group):
    """Custom group that handles swim <target> shortcut."""

    def parse_args(self, ctx: click.Context, args: list[str]) -> list[str]:
        """Parse arguments, treating unknown first args as connect targets."""
        # If first arg exists and is not a known command or option, it's a target
        if args and not args[0].startswith("-"):
            cmd = self.get_command(ctx, args[0])
            if cmd is None:
                # Not a known command, inject --target option
                args = ["--target", args[0]] + args[1:]
        return super().parse_args(ctx, args)


@click.group(cls=SwimGroup, invoke_without_command=True)
@click.option("--target", hidden=True, help="Server target to connect to.")
@click.option("--version", is_flag=True, help="Show version and exit.")
@click.option("-s", "--sudo", "sudo_target", metavar="TARGET", help="Update sudo password for TARGET.")
@click.pass_context
def cli(
    ctx: click.Context,
    target: str | None,
    version: bool,
    sudo_target: str | None,
) -> None:
    """Swim - SSH connection manager for your servers.

    \b
    Connect to a server:
      swim <target>

    \b
    Target formats:
      swim myserver           Connect by alias
      swim root@myserver      Override the default user
      swim myserver@prod      Specify the project
      swim root@myserver@prod Full specification

    \b
    Examples:
      swim web-01             Connect to web-01
      swim add web-02         Add a new server
      swim list               List all servers
      swim health             Check all servers
      swim remove web-01      Remove a server
    """
    if version:
        click.echo(f"swim {__version__}")
        ctx.exit(0)

    if sudo_target:
        from swim.commands.sudo import update_sudo_password

        if not update_sudo_password(sudo_target):
            ctx.exit(1)
        ctx.exit(0)

    # If we have a target and no subcommand, connect to it
    if ctx.invoked_subcommand is None and target:
        from swim.commands.connect import handle_connect

        handle_connect(ctx, target)
        return

    # If no target and no subcommand, show help
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


# Register all commands
register_commands(cli)


def main() -> None:
    """Main entry point for the swim CLI."""
    cli()


if __name__ == "__main__":
    main()
