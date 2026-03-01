"""List command for Swim CLI.

Implements `swim list` commands to display projects and servers
in tree and table formats.
"""

from __future__ import annotations

from typing import TextIO

import click
from rich.console import Console
from rich.table import Table
from rich.tree import Tree

from swim.core.config import Config, Project, load_config
from swim.ui import console, error, info


def get_project_by_name(config: Config, name: str) -> Project | None:
    """Get a project by name.

    Args:
        config: The configuration.
        name: The project name.

    Returns:
        The project if found, None otherwise.
    """
    return config.projects.get(name)


def format_tree(config: Config, output: TextIO | None = None) -> None:
    """Format configuration as a tree view.

    Args:
        config: The configuration to format.
        output: Optional output stream (for testing). If None, uses console.
    """
    if not config.projects:
        msg = "No projects configured. Use 'swim add <alias>' to add a server."
        if output:
            output.write(msg + "\n")
        else:
            info(msg)
        return

    # Create the root tree
    tree = Tree("[bold]Swim Infrastructure[/bold]")

    for project_name, project in sorted(config.projects.items()):
        # Mark default project
        if project_name == config.default_project:
            project_label = f"[bold cyan]{project_name}[/bold cyan] [dim](default)[/dim]"
        else:
            project_label = f"[cyan]{project_name}[/cyan]"

        project_node = tree.add(project_label)

        if not project.servers:
            project_node.add("[dim]No servers[/dim]")
        else:
            for alias, server in sorted(project.servers.items()):
                port_info = f":{server.port}" if server.port != 22 else ""
                swims_info = f" swims:{server.swims_port}" if server.swims_port else ""
                server_label = (
                    f"[green]{alias}[/green] "
                    f"[dim]{server.user}@{server.address}{port_info}{swims_info}[/dim]"
                )
                project_node.add(server_label)

    if output:
        # For testing, render to string
        string_console = Console(file=output, force_terminal=False, width=80)
        string_console.print(tree)
    else:
        console.print(tree)


def format_projects_table(config: Config, output: TextIO | None = None) -> None:
    """Format projects as a table.

    Args:
        config: The configuration to format.
        output: Optional output stream (for testing). If None, uses console.
    """
    if not config.projects:
        msg = "No projects configured. Use 'swim add <alias>' to add a server."
        if output:
            output.write(msg + "\n")
        else:
            info(msg)
        return

    table = Table(title="Projects")
    table.add_column("Project", style="cyan")
    table.add_column("Servers", justify="right")
    table.add_column("Default", justify="center")

    for project_name, project in sorted(config.projects.items()):
        server_count = str(len(project.servers))
        is_default = "✓" if project_name == config.default_project else ""
        table.add_row(project_name, server_count, is_default)

    if output:
        string_console = Console(file=output, force_terminal=False, width=80)
        string_console.print(table)
    else:
        console.print(table)


def format_servers_table(project: Project, output: TextIO | None = None) -> None:
    """Format servers in a project as a table.

    Args:
        project: The project to format.
        output: Optional output stream (for testing). If None, uses console.
    """
    if not project.servers:
        msg = f"No servers in project '{project.name}'. Use 'swim add <alias> -p {project.name}' to add one."
        if output:
            output.write(msg + "\n")
        else:
            info(msg)
        return

    table = Table(title=f"Servers in '{project.name}'")
    table.add_column("Alias", style="green")
    table.add_column("Address")
    table.add_column("Port", justify="right")
    table.add_column("User")
    table.add_column("Swims Port", justify="right")

    for alias, server in sorted(project.servers.items()):
        swims_port_str = str(server.swims_port) if server.swims_port else "-"
        table.add_row(
            alias,
            server.address,
            str(server.port),
            server.user,
            swims_port_str,
        )

    if output:
        string_console = Console(file=output, force_terminal=False, width=80)
        string_console.print(table)
    else:
        console.print(table)


def format_all_servers_table(config: Config, output: TextIO | None = None) -> None:
    """Format all servers from all projects as a table.

    Args:
        config: The configuration to format.
        output: Optional output stream (for testing). If None, uses console.
    """
    if not config.projects:
        msg = "No projects configured. Use 'swim add <alias>' to add a server."
        if output:
            output.write(msg + "\n")
        else:
            info(msg)
        return

    # Check if there are any servers
    total_servers = sum(len(p.servers) for p in config.projects.values())
    if total_servers == 0:
        msg = "No servers configured. Use 'swim add <alias>' to add a server."
        if output:
            output.write(msg + "\n")
        else:
            info(msg)
        return

    table = Table(title="All Servers")
    table.add_column("Project", style="cyan")
    table.add_column("Alias", style="green")
    table.add_column("Address")
    table.add_column("Port", justify="right")
    table.add_column("User")
    table.add_column("Swims Port", justify="right")

    for project_name, project in sorted(config.projects.items()):
        for alias, server in sorted(project.servers.items()):
            swims_port_str = str(server.swims_port) if server.swims_port else "-"
            table.add_row(
                project_name,
                alias,
                server.address,
                str(server.port),
                server.user,
                swims_port_str,
            )

    if output:
        string_console = Console(file=output, force_terminal=False, width=80)
        string_console.print(table)
    else:
        console.print(table)


@click.command("list")
@click.argument("project", required=False)
@click.option("-p", "--projects", is_flag=True, help="Show only projects")
@click.option("--table", "use_table", is_flag=True, help="Use table format instead of tree")
@click.pass_context
def list_cmd(
    ctx: click.Context,
    project: str | None,
    projects: bool,
    use_table: bool,
) -> None:
    """List projects and servers.

    Without arguments, shows all projects and servers in tree view.

    Use -p/--projects to show only project names.

    Use PROJECT to filter servers by project name.
    """
    config = load_config()

    # Projects-only mode
    if projects:
        format_projects_table(config)
        return

    # Project filter mode
    if project:
        proj = get_project_by_name(config, project)
        if proj is None:
            error(f"Project not found: {project}")
            ctx.exit(1)
        format_servers_table(proj)
        return

    # Default: show all in tree or table
    if use_table:
        format_all_servers_table(config)
    else:
        format_tree(config)
