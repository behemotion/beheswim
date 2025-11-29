"""Unit tests for Resolver module."""

from __future__ import annotations

import pytest

from swim.core.config import Config, Project, Server
from swim.core.resolver import (
    ParsedTarget,
    find_server,
    find_servers_by_alias,
    parse_target,
)


@pytest.fixture
def sample_config() -> Config:
    """Create a sample config for testing."""
    return Config(
        default_project="hosts",
        projects={
            "hosts": Project(
                name="hosts",
                servers={
                    "web-01": Server(alias="web-01", address="192.168.1.10", user="admin"),
                    "db-01": Server(alias="db-01", address="192.168.1.20", user="postgres"),
                },
            ),
            "production": Project(
                name="production",
                servers={
                    "api-01": Server(alias="api-01", address="10.0.1.5", user="deploy"),
                    "web-01": Server(alias="web-01", address="10.0.1.10", user="deploy"),
                },
            ),
        },
    )


class TestParseTarget:
    """Tests for target string parsing."""

    def test_parse_simple_alias(self) -> None:
        """Should parse simple server alias."""
        result = parse_target("web-01")

        assert result.alias == "web-01"
        assert result.user is None
        assert result.project is None

    def test_parse_user_at_alias(self) -> None:
        """Should parse user@alias format."""
        result = parse_target("admin@web-01")

        assert result.alias == "web-01"
        assert result.user == "admin"
        assert result.project is None

    def test_parse_alias_at_project(self) -> None:
        """Should parse alias@project format."""
        result = parse_target("web-01@production")

        assert result.alias == "web-01"
        assert result.user is None
        assert result.project == "production"

    def test_parse_full_format(self) -> None:
        """Should parse user@alias@project format."""
        result = parse_target("deploy@api-01@production")

        assert result.alias == "api-01"
        assert result.user == "deploy"
        assert result.project == "production"

    def test_parse_empty_string_raises(self) -> None:
        """Should raise error for empty target."""
        with pytest.raises(ValueError, match="empty"):
            parse_target("")

    def test_parse_whitespace_only_raises(self) -> None:
        """Should raise error for whitespace-only target."""
        with pytest.raises(ValueError, match="empty"):
            parse_target("   ")


class TestFindServer:
    """Tests for server lookup."""

    def test_find_in_default_project(self, sample_config: Config) -> None:
        """Should find server in default project first."""
        target = parse_target("web-01")

        result = find_server(sample_config, target)

        assert result is not None
        project, server = result
        assert project.name == "hosts"
        assert server.address == "192.168.1.10"

    def test_find_with_explicit_project(self, sample_config: Config) -> None:
        """Should find server in specified project."""
        target = parse_target("web-01@production")

        result = find_server(sample_config, target)

        assert result is not None
        project, server = result
        assert project.name == "production"
        assert server.address == "10.0.1.10"

    def test_find_unique_alias_globally(self, sample_config: Config) -> None:
        """Should find unique alias across all projects."""
        target = parse_target("api-01")

        result = find_server(sample_config, target)

        assert result is not None
        project, server = result
        assert project.name == "production"
        assert server.alias == "api-01"

    def test_not_found_returns_none(self, sample_config: Config) -> None:
        """Should return None when server not found."""
        target = parse_target("nonexistent")

        result = find_server(sample_config, target)

        assert result is None

    def test_not_found_in_specified_project(self, sample_config: Config) -> None:
        """Should return None when server not in specified project."""
        target = parse_target("api-01@hosts")  # api-01 is in production, not hosts

        result = find_server(sample_config, target)

        assert result is None


class TestFindServersByAlias:
    """Tests for finding all servers with given alias."""

    def test_find_single_match(self, sample_config: Config) -> None:
        """Should find single server with unique alias."""
        results = find_servers_by_alias(sample_config, "api-01")

        assert len(results) == 1
        project, server = results[0]
        assert project.name == "production"

    def test_find_multiple_matches(self, sample_config: Config) -> None:
        """Should find all servers with duplicate alias."""
        results = find_servers_by_alias(sample_config, "web-01")

        assert len(results) == 2
        projects = {p.name for p, _ in results}
        assert projects == {"hosts", "production"}

    def test_find_no_matches(self, sample_config: Config) -> None:
        """Should return empty list when no matches."""
        results = find_servers_by_alias(sample_config, "nonexistent")

        assert results == []


class TestParsedTarget:
    """Tests for ParsedTarget dataclass."""

    def test_has_user_override(self) -> None:
        """Should correctly identify user override."""
        with_user = ParsedTarget(alias="web-01", user="admin", project=None)
        without_user = ParsedTarget(alias="web-01", user=None, project=None)

        assert with_user.has_user_override is True
        assert without_user.has_user_override is False

    def test_has_project_override(self) -> None:
        """Should correctly identify project override."""
        with_project = ParsedTarget(alias="web-01", user=None, project="production")
        without_project = ParsedTarget(alias="web-01", user=None, project=None)

        assert with_project.has_project_override is True
        assert without_project.has_project_override is False
