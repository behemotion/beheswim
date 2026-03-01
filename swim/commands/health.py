"""Health command for Swim CLI.

Implements `swim health` to check server health across
projects and individual servers.
"""

from __future__ import annotations

from pathlib import Path

import click
from rich.table import Table

from swim.core.config import Config, Project, Server, load_config, resolve_swims_port
from swim.core.health import HealthResult, HealthStatus, check_health
from swim.core.keyring_manager import get_credential
from swim.core.resolver import find_server, parse_target
from swim.ui import console, error, info, swims_error, warning

# Status display — SSH/Tier-1 checks (HealthStatus enum keys)
STATUS_COLORS = {
    HealthStatus.HEALTHY: "green",
    HealthStatus.DEGRADED: "yellow",
    HealthStatus.UNHEALTHY: "red",
    HealthStatus.UNKNOWN: "dim",
}

STATUS_ICONS = {
    HealthStatus.HEALTHY: "✓",
    HealthStatus.DEGRADED: "⚠",
    HealthStatus.UNHEALTHY: "✖",
    HealthStatus.UNKNOWN: "?",
}

# Status display — swims HTTP API (string keys from JSON response)
SWIMS_STATUS_COLORS = {
    "healthy": "green",
    "unhealthy": "red",
    "degraded": "yellow",
    "timeout": "red",
    "error": "red",
}

SWIMS_STATUS_ICONS = {
    "healthy": "✓",
    "unhealthy": "✖",
    "degraded": "⚠",
    "timeout": "⏱",
    "error": "✖",
}


def check_server_health(
    project: Project,
    server: Server,
    use_ssh: bool = False,
) -> HealthResult:
    """Run health check on a single server.

    Args:
        project: The project containing the server.
        server: The server to check.
        use_ssh: Whether to use SSH for Tier 2 checks.

    Returns:
        HealthResult with check results.
    """
    password = None
    key_path = None

    if use_ssh:
        password = get_credential(project.name, server.alias, server.user)
        if server.ssh_key:
            key_path = str(Path(server.ssh_key).expanduser())

    return check_health(
        host=server.address,
        port=server.port,
        user=server.user if use_ssh else None,
        password=password if use_ssh else None,
        key_path=key_path if use_ssh else None,
    )


def display_single_result(result: HealthResult, server_alias: str) -> None:
    """Display detailed health check result for a single server.

    Args:
        result: The health check result.
        server_alias: The server alias for display.
    """
    status = result.status
    color = STATUS_COLORS.get(status, "white")
    icon = STATUS_ICONS.get(status, "?")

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


def display_summary_table(
    results: list[tuple[str, str, HealthResult]],
) -> None:
    """Display summary table for multiple health checks.

    Args:
        results: List of (project_name, server_alias, result) tuples.
    """
    table = Table(title="Health Check Summary")
    table.add_column("Project", style="cyan")
    table.add_column("Server", style="green")
    table.add_column("Status")
    table.add_column("Ping")
    table.add_column("Port")

    for project_name, server_alias, result in results:
        status = result.status
        color = STATUS_COLORS.get(status, "white")
        icon = STATUS_ICONS.get(status, "?")
        status_str = f"[{color}]{icon} {status.value}[/{color}]"

        ping_str = ""
        port_str = ""
        if result.tier1:
            ping_str = "[green]✓[/green]" if result.tier1.ping_ok else "[red]✖[/red]"
            if result.tier1.latency_ms:
                ping_str += f" {result.tier1.latency_ms:.0f}ms"
            port_str = "[green]✓[/green]" if result.tier1.port_ok else "[red]✖[/red]"

        table.add_row(project_name, server_alias, status_str, ping_str, port_str)

    console.print()
    console.print(table)
    console.print()


def health_check_all(config: Config, use_ssh: bool) -> bool:
    """Run health checks on all servers in all projects.

    Args:
        config: The configuration.
        use_ssh: Whether to use SSH for Tier 2 checks.

    Returns:
        True if all servers are healthy.
    """
    if not config.projects:
        info("No projects configured. Use 'swim add <alias>' to add a server.")
        return True

    results: list[tuple[str, str, HealthResult]] = []
    total_servers = sum(len(p.servers) for p in config.projects.values())

    if total_servers == 0:
        info("No servers configured. Use 'swim add <alias>' to add a server.")
        return True

    info(f"Running health checks on {total_servers} server(s)...")

    for project_name, project in sorted(config.projects.items()):
        for alias, server in sorted(project.servers.items()):
            result = check_server_health(project, server, use_ssh)
            results.append((project_name, alias, result))

    display_summary_table(results)

    # Return False if any server is unhealthy
    return all(r[2].status != HealthStatus.UNHEALTHY for r in results)


def health_check_project(config: Config, project_name: str, use_ssh: bool) -> bool:
    """Run health checks on all servers in a project.

    Args:
        config: The configuration.
        project_name: The project name.
        use_ssh: Whether to use SSH for Tier 2 checks.

    Returns:
        True if all servers are healthy.
    """
    if project_name not in config.projects:
        error(f"Project not found: {project_name}")
        return False

    project = config.projects[project_name]

    if not project.servers:
        info(f"No servers in project '{project_name}'.")
        return True

    results: list[tuple[str, str, HealthResult]] = []
    info(f"Running health checks on {len(project.servers)} server(s) in '{project_name}'...")

    for alias, server in sorted(project.servers.items()):
        result = check_server_health(project, server, use_ssh)
        results.append((project_name, alias, result))

    display_summary_table(results)

    return all(r[2].status != HealthStatus.UNHEALTHY for r in results)


def health_check_target(config: Config, target_str: str, use_ssh: bool) -> bool:
    """Run health check on a specific server.

    Args:
        config: The configuration.
        target_str: The target string.
        use_ssh: Whether to use SSH for Tier 2 checks.

    Returns:
        True if server is healthy.
    """
    parsed = parse_target(target_str)
    result = find_server(config, parsed)

    if result is None:
        # Maybe it's a project name?
        if target_str in config.projects:
            return health_check_project(config, target_str, use_ssh)
        error(f"Server or project not found: {target_str}")
        return False

    project, server = result
    info(f"Running health check on {server.alias} ({server.address})...")

    if use_ssh and not get_credential(project.name, server.alias, server.user) and not server.ssh_key:
        warning("No credentials found. Running Tier 1 checks only.")
        use_ssh = False

    health_result = check_server_health(project, server, use_ssh)
    display_single_result(health_result, server.alias)

    return health_result.status != HealthStatus.UNHEALTHY


def display_swims_health(health_data: dict, verbose: bool) -> None:
    """Display health data from swims HTTP API.

    Args:
        health_data: Response from /health endpoint.
        verbose: Show detailed plugin info.
    """
    status = health_data.get("status", "unknown")
    message = health_data.get("message", "")

    color = SWIMS_STATUS_COLORS.get(status, "white")
    icon = SWIMS_STATUS_ICONS.get(status, "?")

    console.print("\n[bold]Swims Health Check[/bold]")
    console.print(f"Status: [{color}]{icon} {status.upper()}[/{color}]")
    console.print(f"Message: {message}")

    # Show system metrics if available
    if "system" in health_data:
        system = health_data["system"]
        console.print()
        table = Table(title="System Metrics")
        table.add_column("Metric", style="cyan")
        table.add_column("Value")

        if "hostname" in system:
            table.add_row("Hostname", system["hostname"])
        if "cpu" in system:
            table.add_row("CPU", f"{system['cpu']:.1f}%")
        if "memory" in system:
            table.add_row("Memory", f"{system['memory']:.1f}%")
        if "load" in system:
            load_str = ", ".join(f"{load_val:.2f}" for load_val in system["load"])
            table.add_row("Load", load_str)
        if "uptime" in system:
            hours = system["uptime"] // 3600
            mins = (system["uptime"] % 3600) // 60
            table.add_row("Uptime", f"{hours}h {mins}m")

        console.print(table)

    # Show plugin status
    plugins = health_data.get("plugins", [])
    if plugins:
        console.print()
        table = Table(title="Plugin Health")
        table.add_column("Plugin", style="cyan")
        table.add_column("Status")
        if verbose:
            table.add_column("Version")
            table.add_column("Duration")
            table.add_column("Message")

        for plugin in plugins:
            name = plugin.get("name", "unknown")
            p_status = plugin.get("status", "unknown")
            p_color = SWIMS_STATUS_COLORS.get(p_status, "white")
            p_icon = SWIMS_STATUS_ICONS.get(p_status, "?")
            status_str = f"[{p_color}]{p_icon} {p_status}[/{p_color}]"

            if verbose:
                version = plugin.get("version", "")
                duration = f"{plugin.get('duration_ms', 0):.1f}ms" if "duration_ms" in plugin else ""
                msg = plugin.get("message", "")
                table.add_row(name, status_str, version, duration, msg)

                # Show warnings if any
                warnings = plugin.get("warnings", [])
                if warnings:
                    for w in warnings:
                        console.print(f"  [yellow]⚠ {name}:[/yellow] {w}")
            else:
                table.add_row(name, status_str)

        console.print(table)

    console.print()


@click.command("health")
@click.argument("target", required=False)
@click.option("--ssh", is_flag=True, help="Use SSH for Tier 2 agent checks.")
@click.option("-v", "--verbose", is_flag=True, help="Show detailed plugin info.")
@click.pass_context
def health_cmd(ctx: click.Context, target: str | None, ssh: bool, verbose: bool) -> None:
    """Check server health.

    \b
    Without arguments, checks all servers in all projects.
    With a project name, checks all servers in that project.
    With a server target, checks that specific server.
    Use -v for detailed plugin info from swims.

    \b
    Examples:
      swim health                 Check all servers
      swim health production      Check all servers in 'production' project
      swim health web-01          Check specific server
      swim health --ssh web-01    Include Tier 2 agent checks
      swim health -v web-01       Show verbose plugin info
    """
    config = load_config()

    if target is None:
        # Check all servers
        success = health_check_all(config, ssh)
    else:
        # Check specific target (could be project or server)
        success = health_check_target(config, target, ssh)

        # If checking a single server and verbose, also query swims
        if verbose:
            try:
                from swim.core.swims_client import SwimsClient

                parsed = parse_target(target)
                server_result = find_server(config, parsed)
                if server_result:
                    _, server = server_result
                    swims_port = resolve_swims_port(server, config)
                    client = SwimsClient(host=server.address, port=swims_port)
                    health_data = client.get_health(verbose=True)
                    display_swims_health(health_data, verbose=True)
            except Exception as e:
                swims_error(f"Could not fetch swims health from {target}", e)

    if not success:
        ctx.exit(1)
