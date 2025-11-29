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
from rich.table import Table

from swim.core.config import Config, Project, Server, load_config
from swim.core.health import HealthResult, HealthStatus, check_health
from swim.core.keyring_manager import get_credential, set_credential
from swim.core.resolver import (
    find_server,
    find_servers_by_alias,
    parse_target,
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


def resolve_target(config: Config, target_str: str) -> tuple[Project, Server, str] | None:
    """Resolve a target string to a project, server, and username.

    Handles ambiguous aliases by prompting user for selection.

    Args:
        config: The configuration.
        target_str: The target string to resolve.

    Returns:
        Tuple of (project, server, username) or None if not found.
    """
    parsed = parse_target(target_str)

    # Try direct resolution first
    result = find_server(config, parsed)

    if result is not None:
        project, server = result
        user = parsed.user if parsed.user else server.user
        return project, server, user

    # Check for ambiguous matches
    if not parsed.project:
        matches = find_servers_by_alias(config, parsed.alias)
        if len(matches) > 1:
            # Prompt user to select
            console.print(f"\n[warning]Multiple servers found with alias '{parsed.alias}':[/warning]\n")
            for i, (proj, srv) in enumerate(matches, 1):
                console.print(f"  {i}. {srv.alias} @ {proj.name} ({srv.address})")
            console.print()

            from rich.prompt import IntPrompt

            choice = IntPrompt.ask(
                "Select server",
                choices=[str(i) for i in range(1, len(matches) + 1)],
            )
            project, server = matches[choice - 1]
            user = parsed.user if parsed.user else server.user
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
) -> bool:
    """Connect to a server and start interactive session.

    Args:
        project: The project containing the server.
        server: The server to connect to.
        user: The username.
        password: The password (may be None for key auth).

    Returns:
        True if connection was successful.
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
            return True
    except SSHAuthenticationError:
        return False
    except SSHConnectionError as e:
        error(str(e))
        return False


def display_health_result(result: HealthResult, server_alias: str) -> None:
    """Display health check results.

    Args:
        result: The health check result.
        server_alias: The server alias for display.
    """
    # Overall status
    status = result.status
    status_colors = {
        HealthStatus.HEALTHY: "green",
        HealthStatus.DEGRADED: "yellow",
        HealthStatus.UNHEALTHY: "red",
        HealthStatus.UNKNOWN: "dim",
    }
    status_icons = {
        HealthStatus.HEALTHY: "✓",
        HealthStatus.DEGRADED: "⚠",
        HealthStatus.UNHEALTHY: "✖",
        HealthStatus.UNKNOWN: "?",
    }

    color = status_colors.get(status, "white")
    icon = status_icons.get(status, "?")

    console.print(f"\n[bold]Health Check: {server_alias}[/bold]")
    console.print(f"Status: [{color}]{icon} {status.value.upper()}[/{color}]\n")

    # Tier 1 results
    if result.tier1:
        table = Table(title="Network Checks (Tier 1)")
        table.add_column("Check", style="cyan")
        table.add_column("Status")
        table.add_column("Details")

        ping_status = "[green]✓ OK[/green]" if result.tier1.ping_ok else "[red]✖ FAIL[/red]"
        ping_details = f"{result.tier1.latency_ms:.1f}ms" if result.tier1.latency_ms else result.tier1.ping_error or ""
        table.add_row("Ping", ping_status, ping_details)

        port_status = "[green]✓ OK[/green]" if result.tier1.port_ok else "[red]✖ FAIL[/red]"
        port_details = result.tier1.port_error or ""
        table.add_row("Port 22", port_status, port_details)

        console.print(table)
        console.print()

    # Tier 2 results
    if result.tier2:
        table = Table(title="Agent Checks (Tier 2)")
        table.add_column("Metric", style="cyan")
        table.add_column("Value")

        agent_status = "[green]✓ Running[/green]" if result.tier2.agent_ok else "[red]✖ Not Running[/red]"
        table.add_row("Agent", agent_status)

        if result.tier2.agent_ok:
            if result.tier2.cpu is not None:
                table.add_row("CPU Usage", f"{result.tier2.cpu:.1f}%")
            if result.tier2.memory is not None:
                table.add_row("Memory Usage", f"{result.tier2.memory:.1f}%")
            if result.tier2.load:
                load_str = ", ".join(f"{load:.2f}" for load in result.tier2.load)
                table.add_row("Load Average", load_str)
        elif result.tier2.error:
            table.add_row("Error", f"[dim]{result.tier2.error}[/dim]")

        console.print(table)
        console.print()


@click.command("connect")
@click.argument("target")
@click.option("--health", is_flag=True, help="Run health check instead of connecting")
@click.option("--ssh", is_flag=True, help="Use SSH for Tier 2 health checks")
@click.pass_context
def connect(ctx: click.Context, target: str, health: bool, ssh: bool) -> None:
    """Connect to a managed server.

    TARGET can be:
      - alias: Connect to server by alias
      - user@alias: Override the default user
      - alias@project: Specify the project
      - user@alias@project: Full specification

    Use --health to run health checks instead of connecting.
    Use --ssh with --health to include Tier 2 agent checks.
    """
    config = load_config()
    resolved = resolve_target(config, target)

    if resolved is None:
        error(f"Server not found: {target}")
        ctx.exit(1)

    project, server, user = resolved

    # Health check mode
    if health:
        password = None
        key_path = None

        if ssh:
            # Get credentials for Tier 2 checks
            password = get_credential(project.name, server.alias, user)
            if server.ssh_key:
                key_path = str(Path(server.ssh_key).expanduser())

            if not password and not key_path:
                warning("No credentials found. Running Tier 1 checks only.")

        info(f"Running health check on {server.alias} ({server.address})...")

        result = check_health(
            host=server.address,
            port=server.port,
            user=user if ssh else None,
            password=password if ssh else None,
            key_path=key_path if ssh else None,
        )

        display_health_result(result, server.alias)

        # Exit with appropriate code
        if result.status == HealthStatus.UNHEALTHY:
            ctx.exit(1)
        ctx.exit(0)

    # Normal connection mode
    password = get_password_for_server(project, server, user)

    # First connection attempt
    if connect_to_server(project, server, user, password):
        ctx.exit(0)

    # Auth failed - try inline re-authentication
    max_retries = 3
    for _attempt in range(max_retries):
        warning("Authentication failed. Please try again.")
        from swim.ui import prompt_password

        password = prompt_password(f"Password for {user}@{server.address}")
        if not password:
            error("Connection cancelled.")
            ctx.exit(1)

        if connect_to_server(project, server, user, password):
            # Save successful credentials
            from rich.prompt import Confirm

            if Confirm.ask("Save password to keyring?", default=True):
                set_credential(project.name, server.alias, user, password)
                success("Credentials saved.")
            ctx.exit(0)

    error("Maximum authentication attempts exceeded.")
    ctx.exit(1)
