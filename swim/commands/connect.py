"""Connect command for Swim CLI.

Implements `swim <target>` to open SSH sessions to managed servers.
Handles target resolution, credential lookup, and interactive sessions.
"""

from __future__ import annotations

import os
import select
import sys
import termios
import tty
from pathlib import Path

import click

from swim.core.config import Config, Project, Server, load_config
from swim.core.errors import ExitCode
from swim.core.keyring_manager import get_credential, set_credential
from swim.core.resolver import (
    find_servers_by_alias,
    resolve_ambiguous_target,
)
from swim.core.ssh import SSHAuthenticationError, SSHConnection, SSHConnectionError
from swim.ui import console, error, info, success, warning


def get_terminal_size() -> tuple[int, int]:
    """Get the current terminal size.

    Returns:
        Tuple of (width, height) in characters.
    """
    try:
        size = os.get_terminal_size()
        return size.columns, size.lines
    except OSError:
        return 80, 24


def run_interactive_session(channel) -> None:
    """Run an interactive SSH session.

    Args:
        channel: Paramiko channel for the session.
    """
    oldtty = termios.tcgetattr(sys.stdin)
    try:
        tty.setraw(sys.stdin.fileno())
        tty.setcbreak(sys.stdin.fileno())
        channel.settimeout(0.0)

        while True:
            r, w, e = select.select([channel, sys.stdin], [], [])
            if channel in r:
                try:
                    data = channel.recv(1024)
                    if len(data) == 0:
                        break
                    sys.stdout.write(data.decode("utf-8", errors="replace"))
                    sys.stdout.flush()
                except Exception:
                    break
            if sys.stdin in r:
                data = os.read(sys.stdin.fileno(), 1024)
                if len(data) == 0:
                    break
                channel.send(data)
    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, oldtty)


def resolve_target(
    config: Config, target_str: str
) -> tuple[Project, Server, str] | None:
    """Resolve a target string to a project, server, and username.

    Handles ambiguous aliases by prompting user for selection.
    For 2-part targets (a@b), tries both user@alias and alias@project.

    Args:
        config: The configuration.
        target_str: The target string to resolve.

    Returns:
        Tuple of (project, server, username) or None if not found.
    """
    # Try direct resolution with ambiguous target handling
    result = resolve_ambiguous_target(config, target_str)

    if result is not None:
        project, server, user_override = result
        user = user_override if user_override else server.user
        return project, server, user

    # Check for ambiguous matches (same alias in multiple projects)
    # Extract alias from target for ambiguity check
    parts = target_str.strip().split("@")
    if len(parts) == 1:
        alias = parts[0]
    elif len(parts) == 2:
        # Could be user@alias or alias@project - check both
        alias = parts[0]  # Try as alias first
        matches = find_servers_by_alias(config, alias)
        if not matches:
            alias = parts[1]  # Try as user@alias
    else:
        alias = parts[1]  # user@alias@project - alias is middle part

    matches = find_servers_by_alias(config, alias)
    if len(matches) > 1:
        # Prompt user to select
        console.print(
            f"\n[warning]Multiple servers found with alias '{alias}':[/warning]\n"
        )
        for i, (proj, srv) in enumerate(matches, 1):
            console.print(f"  {i}. {srv.alias} @ {proj.name} ({srv.address})")
        console.print()

        from rich.prompt import IntPrompt

        choice = IntPrompt.ask(
            "Select server",
            choices=[str(i) for i in range(1, len(matches) + 1)],
        )
        project, server = matches[choice - 1]
        # Check if user was specified
        user_override = None
        if len(parts) == 2 and alias == parts[1] or len(parts) == 3:
            user_override = parts[0]
        user = user_override if user_override else server.user
        return project, server, user

    return None


def get_password_for_server(
    project: Project,
    server: Server,
    user: str,
) -> str | None:
    """Get password for a server from keyring or prompt.

    Args:
        project: The project containing the server.
        server: The server to connect to.
        user: The username.

    Returns:
        Password string or None if user cancels.
    """
    # Try keyring first
    password = get_credential(project.name, server.alias, user)
    if password is not None:
        return password

    # Check if server has SSH key
    if server.ssh_key:
        key_path = Path(server.ssh_key).expanduser()
        if key_path.exists():
            # Try key-based auth first (password will be None)
            return None

    # Prompt for password
    from swim.ui import prompt_password

    warning("No stored credentials found.")
    password = prompt_password(f"Password for {user}@{server.address}")
    return password


def connect_to_server(
    project: Project,
    server: Server,
    user: str,
    password: str | None,
) -> ExitCode:
    """Connect to a server and start interactive session.

    Args:
        project: The project containing the server.
        server: The server to connect to.
        user: The username.
        password: The password (may be None for key auth).

    Returns:
        ExitCode.SUCCESS if connection was successful, otherwise error code.
    """
    key_path = None
    if server.ssh_key:
        key_path = str(Path(server.ssh_key).expanduser())

    info(f"Connecting to {user}@{server.address}:{server.port}...")

    conn = SSHConnection(
        host=server.address,
        port=server.port,
        user=user,
        password=password,
        key_path=key_path,
    )

    try:
        with conn:
            width, height = get_terminal_size()
            channel = conn.get_interactive_channel(width=width, height=height)
            success(f"Connected to {server.alias} ({server.address})")
            run_interactive_session(channel)
            return ExitCode.SUCCESS
    except SSHAuthenticationError:
        return ExitCode.AUTHENTICATION_FAILED
    except SSHConnectionError as e:
        error(str(e))
        return ExitCode.CONNECTION_FAILED


def handle_connect(ctx: click.Context, target: str) -> None:
    """Handle connection to a managed server.

    Args:
        ctx: Click context.
        target: Target string (alias, user@alias, alias@project, or user@alias@project).
    """
    config = load_config()
    resolved = resolve_target(config, target)

    if resolved is None:
        error(f"Server not found: {target}")
        ctx.exit(ExitCode.NOT_FOUND)

    project, server, user = resolved
    password = get_password_for_server(project, server, user)

    # First connection attempt
    result = connect_to_server(project, server, user, password)
    if result == ExitCode.SUCCESS:
        ctx.exit(ExitCode.SUCCESS)

    # Auth failed - try inline re-authentication
    max_retries = 3
    for _attempt in range(max_retries):
        warning("Authentication failed. Please try again.")
        from swim.ui import prompt_password

        password = prompt_password(f"Password for {user}@{server.address}")
        if not password:
            error("Connection cancelled.")
            ctx.exit(ExitCode.AUTHENTICATION_FAILED)

        result = connect_to_server(project, server, user, password)
        if result == ExitCode.SUCCESS:
            # Save successful credentials
            from rich.prompt import Confirm

            if Confirm.ask("Save password to keyring?", default=True):
                set_credential(project.name, server.alias, user, password)
                success("Credentials saved.")
            ctx.exit(ExitCode.SUCCESS)

    ctx.exit(ExitCode.AUTHENTICATION_FAILED)

    error("Maximum authentication attempts exceeded.")
    ctx.exit(1)
