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

    For 2-part targets (ambiguous between user@alias and alias@project),
    returns user@alias format. Use resolve_ambiguous_target() to try
    both interpretations with config context.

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
        # Ambiguous: could be user@alias or alias@project
        # Default to user@alias (SSH convention)
        # Caller should use resolve_ambiguous_target() to try both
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


def resolve_targets(target: str, config: Config) -> list[tuple[str, Server]]:
    """Resolve a target string to a list of (project_name, Server) pairs.

    Handles both project-wide and single-server targets:
    - Project name → all servers in that project
    - Server alias, user@alias, alias@project → single server

    For 2-part targets (a@b), tries user@alias first, then alias@project.

    Args:
        target: The target string.
        config: The configuration.

    Returns:
        List of (project_name, Server) tuples, or empty list if not found.
    """
    # Project name → expand to all servers
    if target in config.projects:
        project = config.projects[target]
        return [(project.name, server) for server in project.servers.values()]

    # Try server resolution (handles user@alias, alias@project interpretations)
    result = resolve_ambiguous_target(config, target)
    if result:
        project, server, _ = result
        return [(project.name, server)]

    return []


def resolve_ambiguous_target(
    config: Config, target_str: str
) -> tuple[Project, Server, str | None] | None:
    """Resolve a target string, trying multiple interpretations for 2-part targets.

    For 2-part targets (a@b), tries both interpretations:
    1. user@alias - look for server 'b' with user override 'a'
    2. alias@project - look for server 'a' in project 'b'

    Args:
        config: The configuration to search.
        target_str: The target string to resolve.

    Returns:
        Tuple of (Project, Server, user_override) if found, None otherwise.
        user_override is None if no user was specified or if alias@project was used.
    """
    target_str = target_str.strip()
    if not target_str:
        return None

    parts = target_str.split("@")

    if len(parts) == 1:
        # Simple alias
        parsed = ParsedTarget(alias=parts[0])
        result = find_server(config, parsed)
        if result:
            return (result[0], result[1], None)
        return None

    elif len(parts) == 2:
        # Ambiguous: try user@alias first, then alias@project
        first, second = parts

        # Try as user@alias
        parsed_user_alias = ParsedTarget(alias=second, user=first)
        result = find_server(config, parsed_user_alias)
        if result:
            return (result[0], result[1], first)

        # Try as alias@project
        parsed_alias_project = ParsedTarget(alias=first, project=second)
        result = find_server(config, parsed_alias_project)
        if result:
            return (result[0], result[1], None)

        return None

    elif len(parts) == 3:
        # user@alias@project - unambiguous
        parsed = ParsedTarget(alias=parts[1], user=parts[0], project=parts[2])
        result = find_server(config, parsed)
        if result:
            return (result[0], result[1], parts[0])
        return None

    return None
