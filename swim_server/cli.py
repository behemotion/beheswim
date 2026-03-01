"""CLI commands for Swim Server Agent.

Provides swims start/stop/status commands for daemon management.
"""

from __future__ import annotations

import json

import click

from swim_server.daemon import (
    DaemonError,
    get_default_pid_path,
    get_status,
    is_running,
    start_foreground,
    stop,
)
from swim_server.metrics import collect_all


@click.command("start")
@click.option("--foreground", "-f", is_flag=True, help="Run in foreground (non-daemon mode)")
@click.option("--port", type=int, default=8018, help="HTTP API port (default: 8018)")
@click.pass_context
def start_cmd(ctx: click.Context, foreground: bool, port: int) -> None:
    """Start the swim server agent.

    By default, starts as a background daemon.
    Use --foreground to run in the foreground.
    """
    pid_file = get_default_pid_path()

    if is_running(pid_file):
        click.echo("Agent is already running", err=True)
        ctx.exit(1)

    if foreground:
        click.echo(f"Starting swim server agent in foreground (port {port})...")
        try:
            start_foreground(pid_file, port=port)
        except KeyboardInterrupt:
            click.echo("\nStopping...")
        except DaemonError as e:
            click.echo(f"Error: {e}", err=True)
            ctx.exit(1)
    else:
        # For now, we only support foreground mode
        # True daemonization requires more complex handling
        click.echo("Starting swim server agent...")
        click.echo("Note: Use --foreground for interactive mode")
        try:
            start_foreground(pid_file, port=port)
        except KeyboardInterrupt:
            click.echo("\nStopping...")
        except DaemonError as e:
            click.echo(f"Error: {e}", err=True)
            ctx.exit(1)


@click.command("stop")
@click.pass_context
def stop_cmd(ctx: click.Context) -> None:
    """Stop the swim server agent."""
    pid_file = get_default_pid_path()

    try:
        stop(pid_file)
        click.echo("Agent stopped")
    except DaemonError as e:
        click.echo(f"Error: {e}", err=True)
        ctx.exit(1)


@click.command("status")
@click.option("--json", "as_json", is_flag=True, help="Output status as JSON")
@click.pass_context
def status_cmd(ctx: click.Context, as_json: bool) -> None:
    """Show swim server agent status.

    Use --json to get machine-readable output with system metrics.
    """
    pid_file = get_default_pid_path()
    daemon_status = get_status(pid_file)

    if as_json:
        # Collect full metrics for JSON output
        if daemon_status["running"]:
            metrics = collect_all()
            metrics["pid"] = daemon_status["pid"]
        else:
            metrics = {
                "status": "stopped",
                "running": False,
                "pid": None,
            }
        click.echo(json.dumps(metrics, indent=2))
    else:
        if daemon_status["running"]:
            click.echo(f"Agent is running (PID: {daemon_status['pid']})")

            # Show basic metrics
            metrics = collect_all()
            click.echo(f"  CPU: {metrics['cpu']:.1f}%")
            click.echo(f"  Memory: {metrics['memory']:.1f}%")
            click.echo(f"  Load: {metrics['load'][0]:.2f}, {metrics['load'][1]:.2f}, {metrics['load'][2]:.2f}")
        else:
            click.echo("Agent is not running")
            ctx.exit(1)


def register_commands(cli: click.Group) -> None:
    """Register all CLI commands.

    Args:
        cli: The main Click group to register commands with.
    """
    cli.add_command(start_cmd)
    cli.add_command(stop_cmd)
    cli.add_command(status_cmd)
