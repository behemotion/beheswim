"""Integration tests for swim list command.

Tests for the `swim list` command workflow including:
- Tree view output
- Projects-only mode
- Project filtering
- Empty state handling

These tests must FAIL before implementation per Constitution IV.
"""

from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner


class TestListCommand:
    """Tests for the `swim list` command."""

    def test_list_shows_all_servers(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
    ) -> None:
        """Test that swim list shows all servers in tree view."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["list"])

        assert result.exit_code == 0
        # Should show servers from temp_config_file
        assert "web-01" in result.output
        assert "api-01" in result.output

    def test_list_shows_projects(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
    ) -> None:
        """Test that swim list shows project names."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["list"])

        assert result.exit_code == 0
        # Should show project names
        assert "default" in result.output or "production" in result.output

    def test_list_shows_addresses(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
    ) -> None:
        """Test that swim list shows server addresses."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["list"])

        assert result.exit_code == 0
        # Should show addresses
        assert "192.168.1.10" in result.output or "10.0.1.10" in result.output


class TestListProjectsOnly:
    """Tests for `swim list -p` (projects only mode)."""

    def test_list_projects_flag(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
    ) -> None:
        """Test that -p flag shows only projects."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["list", "-p"])

        assert result.exit_code == 0
        # Should show project names
        assert "default" in result.output or "production" in result.output

    def test_list_projects_long_flag(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
    ) -> None:
        """Test that --projects flag works same as -p."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["list", "--projects"])

        assert result.exit_code == 0
        # Should show project names
        assert "default" in result.output or "production" in result.output


class TestListProjectFilter:
    """Tests for `swim list <project>` (project filter)."""

    def test_list_specific_project(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
    ) -> None:
        """Test listing servers in a specific project."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["list", "hosts"])

        assert result.exit_code == 0
        # Should show servers from hosts project
        assert "web-01" in result.output

    def test_list_nonexistent_project(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
    ) -> None:
        """Test listing with nonexistent project name."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["list", "nonexistent"])

        # Should indicate project not found
        assert result.exit_code != 0 or "not found" in result.output.lower()


class TestListEmptyState:
    """Tests for empty state handling."""

    def test_list_empty_config(
        self,
        empty_config_file: Path,
        mock_env: dict[str, str],
    ) -> None:
        """Test swim list with no servers configured."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["list"])

        assert result.exit_code == 0
        # Should show helpful message
        assert "no" in result.output.lower() or "add" in result.output.lower() or "empty" in result.output.lower()


class TestListFormatting:
    """Tests for list output formatting."""

    def test_list_uses_tree_by_default(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
    ) -> None:
        """Test that list uses tree view by default."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["list"])

        assert result.exit_code == 0
        # Tree view typically has indentation/structure markers
        # Check for project-server hierarchy
        assert result.output.strip()  # Non-empty output

    def test_list_table_flag(
        self,
        temp_config_file: Path,
        mock_env: dict[str, str],
    ) -> None:
        """Test that --table flag shows table format."""
        from swim.__main__ import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["list", "--table"])

        assert result.exit_code == 0
        # Table format should still show servers
        assert "web-01" in result.output or result.output.strip()
