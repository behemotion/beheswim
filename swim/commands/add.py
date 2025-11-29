"""Add command for Swim CLI.

Implements `swim add <alias>` wizard to onboard new servers.
Handles validation, credential collection, and SSH testing.
"""

from __future__ import annotations

import click

from swim.core.config import Config, Project, Server, load_config, save_config
from swim.core.keyring_manager import set_credential
from swim.core.resolver import parse_target
from swim.core.ssh import SSHAuthenticationError, SSHConnection
from swim.core.validation import (
    is_valid_address,
    is_valid_alias,
    is_valid_port,
    validate_server,
)
from swim.ui import console, error, info, success, warning


def prompt_address() -> str:
    """Prompt for server address.

    Returns:
        Valid server address.
    """
    from rich.prompt import Prompt

    while True:
        address = Prompt.ask("Server address (IP or hostname)")
        if is_valid_address(address):
            return address
        error("Invalid address. Please enter a valid IP or hostname.")


def prompt_port() -> int:
    """Prompt for SSH port.

    Returns:
        Valid port number.
    """
    from rich.prompt import IntPrompt

    port = IntPrompt.ask("SSH port", default=22)
    if is_valid_port(port):
        return port
    warning(f"Invalid port {port}, using default 22")
    return 22


def prompt_username() -> str:
    """Prompt for username.

    Returns:
        Username string.
    """
    from rich.prompt import Prompt

    return Prompt.ask("Username")


def prompt_password() -> str:
    """Prompt for password.

    Returns:
        Password string.
    """
    from swim.ui import prompt_password as ui_prompt_password

    return ui_prompt_password("Password")


def test_ssh_connection(
    address: str,
    port: int,
    user: str,
    password: str,
) -> bool:
    """Test SSH connection with provided credentials.

    Args:
        address: Server address.
        port: SSH port.
        user: Username.
        password: Password.

    Returns:
        True if connection successful.
    """
    info(f"Testing SSH connection to {user}@{address}:{port}...")

    conn = SSHConnection(
        host=address,
        port=port,
        user=user,
        password=password,
    )

    try:
        with conn:
            success("SSH connection successful!")
            return True
    except SSHAuthenticationError:
        error("Authentication failed.")
        return False
    except Exception as e:
        error(f"Connection failed: {e}")
        return False


def add_server_to_config(
    config: Config,
    project_name: str,
    alias: str,
    address: str,
    port: int,
    user: str,
) -> None:
    """Add a server to the configuration.

    Args:
        config: The configuration.
        project_name: The project to add the server to.
        alias: The server alias.
        address: The server address.
        port: The SSH port.
        user: The default username.
    """
    # Ensure project exists
    if project_name not in config.projects:
        config.projects[project_name] = Project(name=project_name)

    project = config.projects[project_name]

    # Add server
    project.servers[alias] = Server(
        alias=alias,
        address=address,
        port=port,
        user=user,
    )

    save_config(config)


def handle_duplicate_alias(
    config: Config,
    project_name: str,
    alias: str,
) -> str:
    """Handle duplicate server alias.

    Args:
        config: The configuration.
        project_name: The project name.
        alias: The server alias.

    Returns:
        Action to take: "update", "rename", or "cancel"
    """
    from rich.prompt import Prompt

    console.print(f"\n[warning]Server '{alias}' already exists in project '{project_name}'.[/warning]\n")
    console.print("  1. Update existing server")
    console.print("  2. Choose a different alias")
    console.print("  3. Cancel")
    console.print()

    choice = Prompt.ask("Choose action", choices=["1", "2", "3"], default="3")

    if choice == "1":
        return "update"
    elif choice == "2":
        return "rename"
    else:
        return "cancel"


def add_user_credential(
    config: Config,
    target_str: str,
    mock_ssh: bool = False,
) -> None:
    """Add a user credential to an existing server.

    Args:
        config: The configuration.
        target_str: Target string in format user@alias or user@alias@project.
        mock_ssh: Whether to skip SSH testing (for tests).
    """
    parsed = parse_target(target_str)

    if not parsed.user:
        error("Please specify a username: user@server")
        return

    # Find the server
    from swim.core.resolver import find_server

    result = find_server(config, parsed)

    if result is None:
        error(f"Server not found: {parsed.alias}")
        return

    project, server = result
    user = parsed.user

    info(f"Adding credentials for {user}@{server.alias}")

    password = prompt_password()

    # Test SSH connection
    if not mock_ssh and not test_ssh_connection(server.address, server.port, user, password):
        error("Failed to add credentials.")
        return

    # Store credentials
    set_credential(project.name, server.alias, user, password)
    success(f"Credentials stored for {user}@{server.alias}")


@click.command("add")
@click.argument("alias")
@click.option("-p", "--project", default=None, help="Project to add server to")
@click.pass_context
def add(ctx: click.Context, alias: str, project: str | None) -> None:
    """Add a new server to Swim.

    ALIAS is the name for the server (e.g., web-01, db-server).

    Use -p/--project to specify a project, otherwise uses default project.

    If ALIAS is in format user@server, adds credentials for an existing server.
    """
    config = load_config()

    # Check if this is a user@server format (adding credentials only)
    if "@" in alias and not alias.startswith("-"):
        add_user_credential(config, alias)
        ctx.exit(0)

    # Validate alias
    if not is_valid_alias(alias):
        error(f"Invalid alias: {alias}")
        error("Alias must be 1-64 characters, alphanumeric with hyphens/underscores.")
        ctx.exit(1)

    # Determine project
    project_name = project if project else config.default_project

    # Check for duplicate
    if project_name in config.projects and alias in config.projects[project_name].servers:
        action = handle_duplicate_alias(config, project_name, alias)
        if action == "cancel":
            info("Operation cancelled.")
            ctx.exit(0)
        elif action == "rename":
            from rich.prompt import Prompt

            alias = Prompt.ask("Enter new alias")
            if not is_valid_alias(alias):
                error("Invalid alias.")
                ctx.exit(1)
            if alias in config.projects[project_name].servers:
                error("Alias already exists.")
                ctx.exit(1)

    console.print(f"\n[header]Adding server: {alias}[/header]\n")

    # Collect server details
    address = prompt_address()
    port = prompt_port()
    user = prompt_username()

    # Validate server connectivity
    info(f"Validating server at {address}:{port}...")
    validation = validate_server(address, port)

    if not validation.ping_ok:
        warning("Could not ping server (this is often normal for cloud servers)")

    if not validation.port_ok:
        error(f"Cannot connect to port {port} on {address}")
        if validation.port_result:
            error(f"Error: {validation.port_result.error}")
        ctx.exit(1)

    success("Server is reachable!")

    # Collect password
    password = prompt_password()

    # Test SSH connection
    max_retries = 3
    for attempt in range(max_retries):
        if test_ssh_connection(address, port, user, password):
            break

        if attempt < max_retries - 1:
            warning("Please try again.")
            password = prompt_password()
        else:
            error("Failed to authenticate. Server not added.")
            ctx.exit(1)

    # Save to config
    add_server_to_config(config, project_name, alias, address, port, user)

    # Save credentials to keyring
    set_credential(project_name, alias, user, password)

    success(f"Server '{alias}' added to project '{project_name}'")
    info(f"Connect with: swim {alias}")


# Register init as alias for add
@click.command("init")
@click.argument("alias")
@click.option("-p", "--project", default=None, help="Project to add server to")
@click.pass_context
def init(ctx: click.Context, alias: str, project: str | None) -> None:
    """Initialize a new server (alias for 'add')."""
    ctx.invoke(add, alias=alias, project=project)
