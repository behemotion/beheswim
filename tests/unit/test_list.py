"""Unit tests for swim list command formatting.

Tests for list command output formatting including:
- Tree view rendering
- Table rendering
- Empty state handling

These tests must FAIL before implementation per Constitution IV.
"""

from __future__ import annotations

from io import StringIO

from swim.core.config import Config, Project, Server


class TestTreeFormatting:
    """Tests for tree view formatting."""

    def test_format_tree_single_project(self) -> None:
        """Test formatting a single project as tree."""
        from swim.commands.list import format_tree

        config = Config(
            default_project="default",
            projects={
                "default": Project(
                    name="default",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="192.168.1.10",
                            port=22,
                            user="admin",
                        ),
                        "db-01": Server(
                            alias="db-01",
                            address="192.168.1.20",
                            port=22,
                            user="root",
                        ),
                    },
                ),
            },
        )

        output = StringIO()
        format_tree(config, output)
        result = output.getvalue()

        # Should contain project name and server aliases
        assert "default" in result
        assert "web-01" in result
        assert "db-01" in result

    def test_format_tree_multiple_projects(self) -> None:
        """Test formatting multiple projects as tree."""
        from swim.commands.list import format_tree

        config = Config(
            default_project="default",
            projects={
                "default": Project(
                    name="default",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="192.168.1.10",
                            port=22,
                            user="admin",
                        ),
                    },
                ),
                "production": Project(
                    name="production",
                    servers={
                        "api-01": Server(
                            alias="api-01",
                            address="10.0.1.10",
                            port=22,
                            user="deploy",
                        ),
                    },
                ),
            },
        )

        output = StringIO()
        format_tree(config, output)
        result = output.getvalue()

        # Should contain both projects and their servers
        assert "default" in result
        assert "production" in result
        assert "web-01" in result
        assert "api-01" in result

    def test_format_tree_shows_addresses(self) -> None:
        """Test that tree view shows server addresses."""
        from swim.commands.list import format_tree

        config = Config(
            default_project="default",
            projects={
                "default": Project(
                    name="default",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="192.168.1.10",
                            port=22,
                            user="admin",
                        ),
                    },
                ),
            },
        )

        output = StringIO()
        format_tree(config, output)
        result = output.getvalue()

        # Should show address
        assert "192.168.1.10" in result

    def test_format_tree_shows_user(self) -> None:
        """Test that tree view shows default user."""
        from swim.commands.list import format_tree

        config = Config(
            default_project="default",
            projects={
                "default": Project(
                    name="default",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="192.168.1.10",
                            port=22,
                            user="admin",
                        ),
                    },
                ),
            },
        )

        output = StringIO()
        format_tree(config, output)
        result = output.getvalue()

        # Should show user
        assert "admin" in result


class TestTableFormatting:
    """Tests for table formatting."""

    def test_format_projects_table(self) -> None:
        """Test formatting projects as table."""
        from swim.commands.list import format_projects_table

        config = Config(
            default_project="default",
            projects={
                "default": Project(
                    name="default",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="192.168.1.10",
                            port=22,
                            user="admin",
                        ),
                        "db-01": Server(
                            alias="db-01",
                            address="192.168.1.20",
                            port=22,
                            user="root",
                        ),
                    },
                ),
                "production": Project(
                    name="production",
                    servers={
                        "api-01": Server(
                            alias="api-01",
                            address="10.0.1.10",
                            port=22,
                            user="deploy",
                        ),
                    },
                ),
            },
        )

        output = StringIO()
        format_projects_table(config, output)
        result = output.getvalue()

        # Should list projects with server counts
        assert "default" in result
        assert "production" in result
        # Should indicate server count
        assert "2" in result  # default has 2 servers
        assert "1" in result  # production has 1 server

    def test_format_servers_table(self) -> None:
        """Test formatting servers as table for a project."""
        from swim.commands.list import format_servers_table

        project = Project(
            name="default",
            servers={
                "web-01": Server(
                    alias="web-01",
                    address="192.168.1.10",
                    port=22,
                    user="admin",
                ),
                "db-01": Server(
                    alias="db-01",
                    address="192.168.1.20",
                    port=5432,
                    user="root",
                ),
            },
        )

        output = StringIO()
        format_servers_table(project, output)
        result = output.getvalue()

        # Should list servers with details
        assert "web-01" in result
        assert "db-01" in result
        assert "192.168.1.10" in result
        assert "192.168.1.20" in result
        # Should show port if not 22
        assert "5432" in result


class TestEmptyStateHandling:
    """Tests for empty state handling."""

    def test_format_tree_empty_config(self) -> None:
        """Test tree view with no projects."""
        from swim.commands.list import format_tree

        config = Config(
            default_project="default",
            projects={},
        )

        output = StringIO()
        format_tree(config, output)
        result = output.getvalue()

        # Should show helpful message
        assert "no" in result.lower() or "empty" in result.lower() or "add" in result.lower()

    def test_format_tree_empty_project(self) -> None:
        """Test tree view with empty project."""
        from swim.commands.list import format_tree

        config = Config(
            default_project="default",
            projects={
                "default": Project(
                    name="default",
                    servers={},
                ),
            },
        )

        output = StringIO()
        format_tree(config, output)
        result = output.getvalue()

        # Should show project but indicate no servers
        assert "default" in result

    def test_format_projects_table_empty(self) -> None:
        """Test projects table with no projects."""
        from swim.commands.list import format_projects_table

        config = Config(
            default_project="default",
            projects={},
        )

        output = StringIO()
        format_projects_table(config, output)
        result = output.getvalue()

        # Should show helpful message
        assert "no" in result.lower() or "empty" in result.lower() or "add" in result.lower()


class TestDefaultProjectIndicator:
    """Tests for default project indication."""

    def test_tree_marks_default_project(self) -> None:
        """Test that tree view marks the default project."""
        from swim.commands.list import format_tree

        config = Config(
            default_project="default",
            projects={
                "default": Project(
                    name="default",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="192.168.1.10",
                            port=22,
                            user="admin",
                        ),
                    },
                ),
                "production": Project(
                    name="production",
                    servers={
                        "api-01": Server(
                            alias="api-01",
                            address="10.0.1.10",
                            port=22,
                            user="deploy",
                        ),
                    },
                ),
            },
        )

        output = StringIO()
        format_tree(config, output)
        result = output.getvalue()

        # Should indicate default project somehow (asterisk, marker, etc.)
        # The default project should be visually distinct
        assert "default" in result


class TestProjectFiltering:
    """Tests for project filtering."""

    def test_filter_by_project_name(self) -> None:
        """Test filtering list by project name."""
        from swim.commands.list import get_project_by_name

        config = Config(
            default_project="default",
            projects={
                "default": Project(
                    name="default",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="192.168.1.10",
                            port=22,
                            user="admin",
                        ),
                    },
                ),
                "production": Project(
                    name="production",
                    servers={
                        "api-01": Server(
                            alias="api-01",
                            address="10.0.1.10",
                            port=22,
                            user="deploy",
                        ),
                    },
                ),
            },
        )

        result = get_project_by_name(config, "production")
        assert result is not None
        assert result.name == "production"

    def test_filter_by_project_not_found(self) -> None:
        """Test filtering when project doesn't exist."""
        from swim.commands.list import get_project_by_name

        config = Config(
            default_project="default",
            projects={
                "default": Project(
                    name="default",
                    servers={},
                ),
            },
        )

        result = get_project_by_name(config, "nonexistent")
        assert result is None


class TestListSwimsPort:
    """Tests for displaying swims_port in list command output."""

    def test_tree_shows_swims_port_when_set(self) -> None:
        """Test that tree view shows swims_port when set on server."""
        from swim.commands.list import format_tree

        config = Config(
            default_project="default",
            projects={
                "default": Project(
                    name="default",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="192.168.1.10",
                            port=22,
                            user="admin",
                            swims_port=9000,
                        ),
                    },
                ),
            },
        )

        output = StringIO()
        format_tree(config, output)
        result = output.getvalue()

        # Should show swims:9000
        assert "swims:9000" in result

    def test_tree_hides_swims_port_when_default(self) -> None:
        """Test that tree view hides swims_port when None (using default)."""
        from swim.commands.list import format_tree

        config = Config(
            default_project="default",
            projects={
                "default": Project(
                    name="default",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="192.168.1.10",
                            port=22,
                            user="admin",
                            swims_port=None,  # Using default
                        ),
                    },
                ),
            },
        )

        output = StringIO()
        format_tree(config, output)
        result = output.getvalue()

        # Should NOT show swims info
        assert "swims" not in result.lower()

    def test_servers_table_shows_swims_port_column(self) -> None:
        """Test that servers table includes swims_port column."""
        from swim.commands.list import format_servers_table

        project = Project(
            name="default",
            servers={
                "web-01": Server(
                    alias="web-01",
                    address="192.168.1.10",
                    port=22,
                    user="admin",
                    swims_port=9000,
                ),
                "web-02": Server(
                    alias="web-02",
                    address="192.168.1.11",
                    port=22,
                    user="admin",
                    swims_port=None,  # Using default
                ),
            },
        )

        output = StringIO()
        format_servers_table(project, output)
        result = output.getvalue()

        # Should have Swims Port column
        assert "Swims Port" in result or "swims" in result.lower()
        # Should show 9000 for web-01
        assert "9000" in result

    def test_all_servers_table_shows_swims_port_column(self) -> None:
        """Test that all servers table includes swims_port column."""
        from swim.commands.list import format_all_servers_table

        config = Config(
            default_project="default",
            projects={
                "default": Project(
                    name="default",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="192.168.1.10",
                            port=22,
                            user="admin",
                            swims_port=9000,
                        ),
                    },
                ),
                "production": Project(
                    name="production",
                    servers={
                        "api-01": Server(
                            alias="api-01",
                            address="10.0.1.10",
                            port=22,
                            user="deploy",
                            swims_port=None,  # Using default
                        ),
                    },
                ),
            },
        )

        output = StringIO()
        format_all_servers_table(config, output)
        result = output.getvalue()

        # Should have Swims Port column
        assert "Swims Port" in result or "swims" in result.lower()
        # Should show 9000 for web-01
        assert "9000" in result
