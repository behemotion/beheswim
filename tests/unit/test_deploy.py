"""Tests for deploy command."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from swim.commands.deploy import _build_wheel, _deploy_to_server, _find_wheel
from swim.core.config import Server
from swim.core.errors import ExitCode


class TestFindWheel:
    """Tests for _find_wheel function."""

    def test_find_wheel_no_dist_dir(self, tmp_path: Path) -> None:
        """Test finding wheel when dist directory doesn't exist."""
        with patch("swim.commands.deploy.Path.__truediv__", return_value=tmp_path):
            result = _find_wheel()
            assert result is None

    def test_find_wheel_no_wheel_files(self, tmp_path: Path) -> None:
        """Test finding wheel when no wheel files exist."""
        dist = tmp_path / "dist"
        dist.mkdir()
        (dist / "readme.txt").touch()

        with patch("swim.commands.deploy.Path.__truediv__", return_value=tmp_path):
            result = _find_wheel()
            assert result is None


class TestBuildWheel:
    """Tests for _build_wheel function."""

    def test_build_wheel_success(self, tmp_path: Path) -> None:
        """Test successful wheel build."""
        wheel = tmp_path / "dist" / "beheswim-0.3.1-py3-none-any.whl"
        wheel.parent.mkdir()
        wheel.touch()

        # Mock subprocess and Path together
        def mock_run(*args, **kwargs):
            return MagicMock(returncode=0)

        with (
            patch("subprocess.run", side_effect=mock_run),
            patch("swim.commands.deploy.Path.__truediv__", return_value=tmp_path),
            patch("swim.commands.deploy._find_wheel", return_value=wheel),
        ):
            result = _build_wheel()
            assert result == wheel

    def test_build_wheel_failure(self, tmp_path: Path) -> None:
        """Test wheel build failure."""
        with (
            patch("subprocess.run") as mock_run,
            patch("swim.commands.deploy.Path.__truediv__", return_value=tmp_path),
        ):
            mock_run.return_value = MagicMock(returncode=1, stderr="Build failed")
            result = _build_wheel()
            assert result is None


class TestDeployToServer:
    """Tests for _deploy_to_server function."""

    @pytest.fixture
    def mock_server(self) -> Server:
        """Create a mock server configuration."""
        return Server(
            alias="test-server",
            address="192.168.1.100",
            user="testuser",
            port=22,
        )

    def test_deploy_to_server_no_credentials(
        self,
        mocker: pytest.FixtureRequest,
        mock_server: Server,
        tmp_path: Path,
    ) -> None:
        """Test deployment fails when no credentials found."""
        wheel = tmp_path / "beheswim-0.3.1-py3-none-any.whl"
        wheel.touch()

        mocker.patch("swim.commands.deploy.get_credential", return_value=None)

        result = _deploy_to_server(
            server=mock_server,
            project_name="test",
            wheel_path=wheel,
            start_daemon=True,
        )
        assert result is False

    def test_deploy_to_server_connection_error(
        self,
        mocker: pytest.FixtureRequest,
        mock_server: Server,
        tmp_path: Path,
    ) -> None:
        """Test deployment fails on connection error."""
        wheel = tmp_path / "beheswim-0.3.1-py3-none-any.whl"
        wheel.touch()

        mocker.patch("swim.commands.deploy.get_credential", return_value="testpass")
        mocker.patch(
            "swim.commands.deploy.SSHConnection",
            side_effect=Exception("Connection failed"),
        )

        result = _deploy_to_server(
            server=mock_server,
            project_name="test",
            wheel_path=wheel,
            start_daemon=True,
        )
        assert result is False

    def test_deploy_to_server_install_verification_failure(
        self,
        mocker: pytest.FixtureRequest,
        mock_server: Server,
        tmp_path: Path,
    ) -> None:
        """Test deployment fails when install verification fails."""
        wheel = tmp_path / "beheswim-0.3.1-py3-none-any.whl"
        wheel.touch()

        # Mock SSH connection
        mock_ssh = mocker.patch("swim.commands.deploy.SSHConnection")
        mock_ssh_instance = mocker.MagicMock()
        mock_ssh.return_value = mock_ssh_instance

        # Mock SFTP session with context manager
        mock_sftp = mocker.MagicMock()
        mock_sftp.return_value.__enter__ = mocker.MagicMock(return_value=mock_sftp)
        mock_sftp.return_value.__exit__ = mocker.MagicMock(return_value=False)
        mock_ssh_instance.sftp = mock_sftp

        # Mock put and chmod operations
        mock_sftp.put = mocker.MagicMock()
        mock_sftp.chmod = mocker.MagicMock()

        # Mock stat to return proper mode
        mock_wheel_stat = mocker.MagicMock()
        mock_wheel_stat.st_mode = 0o100644  # Regular file with 644 permissions
        mock_script_stat = mocker.MagicMock()
        mock_script_stat.st_mode = 0o100700  # Regular file with 700 permissions
        mock_sftp.stat.side_effect = [mock_wheel_stat, mock_script_stat]

        # Return output without "swims" verification string
        mock_ssh_instance.execute.return_value = MagicMock(
            stdout="Installation complete", stderr=""
        )

        mocker.patch("swim.commands.deploy.get_credential", return_value="testpass")

        result = _deploy_to_server(
            server=mock_server,
            project_name="test",
            wheel_path=wheel,
            start_daemon=True,
        )
        assert result is False


class TestDeployCommand:
    """Tests for deploy command CLI."""

    def test_deploy_command_target_not_found(
        self,
        mocker: pytest.FixtureRequest,
    ) -> None:
        """Test deploy command with non-existent target."""
        mocker.patch(
            "swim.commands.deploy.load_config", return_value=MagicMock(projects={})
        )
        mocker.patch("swim.commands.deploy.resolve_targets", return_value=[])

        runner = CliRunner()
        from swim.commands.deploy import deploy_cmd

        result = runner.invoke(deploy_cmd, ["nonexistent"])
        assert result.exit_code == ExitCode.NOT_FOUND

    def test_deploy_command_with_build_option(
        self,
        mocker: pytest.FixtureRequest,
        tmp_path: Path,
    ) -> None:
        """Test deploy command with --build option."""
        wheel = tmp_path / "beheswim-0.3.1-py3-none-any.whl"
        wheel.touch()
        mock_server = MagicMock()
        mock_server.alias = "server"
        mock_server.address = "192.168.1.1"
        mock_server.user = "test"

        mocker.patch("swim.commands.deploy._build_wheel", return_value=wheel)
        mocker.patch(
            "swim.commands.deploy.resolve_targets",
            return_value=[("test", mock_server)],
        )
        mocker.patch("swim.commands.deploy._deploy_to_server", return_value=True)

        runner = CliRunner()
        from swim.commands.deploy import deploy_cmd

        result = runner.invoke(deploy_cmd, ["--build", "server"])
        assert result.exit_code == ExitCode.SUCCESS

    def test_deploy_command_with_no_build_option(
        self,
        mocker: pytest.FixtureRequest,
        tmp_path: Path,
    ) -> None:
        """Test deploy command with --no-build option."""
        wheel = tmp_path / "beheswim-0.3.1-py3-none-any.whl"
        wheel.touch()
        mock_server = MagicMock()
        mock_server.alias = "server"
        mock_server.address = "192.168.1.1"
        mock_server.user = "test"

        mocker.patch("swim.commands.deploy._find_wheel", return_value=wheel)
        mocker.patch(
            "swim.commands.deploy.resolve_targets",
            return_value=[("test", mock_server)],
        )
        mocker.patch("swim.commands.deploy._deploy_to_server", return_value=True)

        runner = CliRunner()
        from swim.commands.deploy import deploy_cmd

        result = runner.invoke(deploy_cmd, ["--no-build", "server"])
        assert result.exit_code == ExitCode.SUCCESS

    def test_deploy_command_with_wheel_option(
        self,
        mocker: pytest.FixtureRequest,
        tmp_path: Path,
    ) -> None:
        """Test deploy command with --wheel option."""
        wheel = tmp_path / "custom.whl"
        wheel.touch()
        mock_server = MagicMock()
        mock_server.alias = "server"
        mock_server.address = "192.168.1.1"
        mock_server.user = "test"

        mocker.patch(
            "swim.commands.deploy.resolve_targets",
            return_value=[("test", mock_server)],
        )
        mocker.patch("swim.commands.deploy._deploy_to_server", return_value=True)

        runner = CliRunner()
        from swim.commands.deploy import deploy_cmd

        result = runner.invoke(deploy_cmd, ["--wheel", str(wheel), "server"])
        assert result.exit_code == ExitCode.SUCCESS
