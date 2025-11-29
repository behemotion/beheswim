"""Target resolution for Swim.

Parses target strings and resolves them to servers in the configuration.
Supports formats: alias, user@alias, alias@project, user@alias@project
"""

from __future__ import annotations

from dataclasses import dataclass

from swim.core.config import Config, Project, Server


@dataclass
class ParsedTarget:
    """Parsed target string components."""

    alias: str
    user: str | None = None
    project: str | None = None

    @property
    def has_user_override(self) -> bool:
        """Check if target specifies a user override."""
        return self.user is not None

    @property
    def has_project_override(self) -> bool:
        """Check if target specifies a project override."""
        return self.project is not None


def parse_target(target: str) -> ParsedTarget:
    """Parse a target string into components.

    Supported formats:
    - alias           -> ParsedTarget(alias="alias")
    - user@alias      -> ParsedTarget(alias="alias", user="user")
    - alias@project   -> ParsedTarget(alias="alias", project="project")
    - user@alias@proj -> ParsedTarget(alias="alias", user="user", project="proj")

    Args:
        target: The target string to parse.

    Returns:
        Parsed target components.

    Raises:
        ValueError: If the target string is empty or invalid.
    """
    target = target.strip()
    if not target:
        raise ValueError("Target cannot be empty")

    parts = target.split("@")

    if len(parts) == 1:
        # Just alias
        return ParsedTarget(alias=parts[0])
    elif len(parts) == 2:
        # Could be user@alias or alias@project
        # Heuristic: server aliases typically contain digits or hyphens with numbers
        # Project names are typically words like "production", "staging", "hosts"
        # Usernames are typically lowercase words like "admin", "deploy"
        #
        # Rule: if first part contains a digit, treat as alias@project
        # Otherwise, treat as user@alias (SSH convention)
        first_has_digit = any(c.isdigit() for c in parts[0])
        if first_has_digit:
            # First part looks like server alias (e.g., web-01@production)
            return ParsedTarget(alias=parts[0], project=parts[1])
        else:
            # First part looks like username (e.g., admin@web-01)
            return ParsedTarget(alias=parts[1], user=parts[0])
    elif len(parts) == 3:
        # user@alias@project
        return ParsedTarget(alias=parts[1], user=parts[0], project=parts[2])
    else:
        raise ValueError(f"Invalid target format: {target}")


def find_server(
    config: Config, target: ParsedTarget
) -> tuple[Project, Server] | None:
    """Find a server matching the parsed target.

    Resolution order:
    1. If project specified, look only in that project
    2. Otherwise, check default project first
    3. Then search all projects for unique match

    Args:
        config: The configuration to search.
        target: The parsed target to find.

    Returns:
        Tuple of (Project, Server) if found, None otherwise.
    """
    alias = target.alias

    # If project specified, look only there
    if target.project:
        project = config.projects.get(target.project)
        if project and alias in project.servers:
            return (project, project.servers[alias])
        return None

    # Check default project first
    default_project = config.projects.get(config.default_project)
    if default_project and alias in default_project.servers:
        return (default_project, default_project.servers[alias])

    # Search all projects for unique match
    matches = find_servers_by_alias(config, alias)

    if len(matches) == 1:
        return matches[0]

    # Multiple matches or no matches - return None
    # Caller should use find_servers_by_alias for ambiguity handling
    return None


def find_servers_by_alias(
    config: Config, alias: str
) -> list[tuple[Project, Server]]:
    """Find all servers with the given alias across all projects.

    Args:
        config: The configuration to search.
        alias: The server alias to find.

    Returns:
        List of (Project, Server) tuples for all matches.
    """
    matches: list[tuple[Project, Server]] = []

    for project in config.projects.values():
        if alias in project.servers:
            matches.append((project, project.servers[alias]))

    return matches
