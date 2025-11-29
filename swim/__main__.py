"""Swim CLI entry point."""

from __future__ import annotations

import click

from swim import __version__
from swim.commands import register_commands


class SwimGroup(click.Group):
    """Custom group that handles swim <target> shortcut."""

    def parse_args(self, ctx: click.Context, args: list[str]) -> list[str]:
        """Parse arguments, treating unknown commands as connect targets."""
        # If first arg looks like a target (not a command or option)
        if args and not args[0].startswith("-"):
            # Check if it's a known command
            cmd = self.get_command(ctx, args[0])
            if cmd is None:
                # Not a known command, treat as connect target
                args = ["connect"] + args
        return super().parse_args(ctx, args)


@click.group(cls=SwimGroup, invoke_without_command=True)
@click.option("--version", is_flag=True, help="Show version and exit.")
@click.option("-s", "--sudo", "sudo_target", metavar="TARGET", help="Update sudo password for TARGET.")
@click.pass_context
def cli(ctx: click.Context, version: bool, sudo_target: str | None) -> None:
    """Swim - Server management CLI with SSH connection management.

    Connect to servers with: swim <target>

    Target formats:
      - alias: Connect to server by alias
      - user@alias: Override the default user
      - alias@project: Specify the project
      - user@alias@project: Full specification
    """
    if version:
        click.echo(f"swim {__version__}")
        ctx.exit(0)

    if sudo_target:
        from swim.commands.sudo import update_sudo_password

        if not update_sudo_password(sudo_target):
            ctx.exit(1)
        ctx.exit(0)

    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


# Register all commands
register_commands(cli)


def main() -> None:
    """Main entry point for the swim CLI."""
    cli()


if __name__ == "__main__":
    main()
