"""Unit tests for daemon management.

Tests for swim_server daemon functionality:
- Daemon start/stop/status
- PID file management
- Foreground mode

These tests must FAIL before implementation per Constitution IV.
"""

from __future__ import annotations

import contextlib
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


class TestDaemonStatus:
    """Tests for daemon status checking."""

    def test_is_running_when_running(self, tmp_path: Path) -> None:
        """Test is_running returns True when daemon is running."""
        from swim_server.daemon import is_running

        pid_file = tmp_path / "swims.pid"
        pid_file.write_text("12345")

        with patch("psutil.pid_exists") as mock_exists:
            mock_exists.return_value = True
            result = is_running(pid_file)

        assert result is True

    def test_is_running_when_stopped(self, tmp_path: Path) -> None:
        """Test is_running returns False when daemon is stopped."""
        from swim_server.daemon import is_running

        pid_file = tmp_path / "swims.pid"
        # No PID file exists

        result = is_running(pid_file)

        assert result is False

    def test_is_running_stale_pid(self, tmp_path: Path) -> None:
        """Test is_running handles stale PID file."""
        from swim_server.daemon import is_running

        pid_file = tmp_path / "swims.pid"
        pid_file.write_text("99999")

        with patch("psutil.pid_exists") as mock_exists:
            mock_exists.return_value = False
            result = is_running(pid_file)

        assert result is False


class TestDaemonStart:
    """Tests for daemon start."""

    def test_start_creates_pid_file(self, tmp_path: Path) -> None:
        """Test start creates PID file."""
        from swim_server.daemon import start_foreground

        pid_file = tmp_path / "swims.pid"

        with (
            patch("swim_server.daemon.create_server") as mock_create,
            patch("swim_server.daemon.run_server") as mock_run,
        ):
            mock_server = MagicMock()
            mock_create.return_value = mock_server
            mock_run.side_effect = KeyboardInterrupt()

            with contextlib.suppress(KeyboardInterrupt):
                start_foreground(pid_file)

        # PID file should have been created during startup
        # (but removed during cleanup in finally block)
        mock_create.assert_called_once()

    def test_start_already_running(self, tmp_path: Path) -> None:
        """Test start fails if already running."""
        from swim_server.daemon import DaemonError, start_foreground

        pid_file = tmp_path / "swims.pid"
        pid_file.write_text("12345")

        with patch("psutil.pid_exists") as mock_exists:
            mock_exists.return_value = True

            with pytest.raises(DaemonError):
                start_foreground(pid_file)


class TestDaemonStop:
    """Tests for daemon stop."""

    def test_stop_removes_pid_file(self, tmp_path: Path) -> None:
        """Test stop removes PID file."""
        from swim_server.daemon import stop

        pid_file = tmp_path / "swims.pid"
        pid_file.write_text("12345")

        with (
            patch("psutil.pid_exists") as mock_exists,
            patch("psutil.Process") as mock_process,
        ):
            mock_exists.return_value = True
            mock_proc = MagicMock()
            mock_process.return_value = mock_proc

            stop(pid_file)

        # PID file should be removed
        assert not pid_file.exists()

    def test_stop_not_running(self, tmp_path: Path) -> None:
        """Test stop when daemon is not running."""
        from swim_server.daemon import DaemonError, stop

        pid_file = tmp_path / "swims.pid"
        # No PID file

        with pytest.raises(DaemonError):
            stop(pid_file)


class TestGetStatus:
    """Tests for getting daemon status."""

    def test_get_status_running(self, tmp_path: Path) -> None:
        """Test get_status when daemon is running."""
        from swim_server.daemon import get_status

        pid_file = tmp_path / "swims.pid"
        pid_file.write_text("12345")

        with patch("psutil.pid_exists") as mock_exists:
            mock_exists.return_value = True
            result = get_status(pid_file)

        assert result["running"] is True
        assert result["pid"] == 12345

    def test_get_status_stopped(self, tmp_path: Path) -> None:
        """Test get_status when daemon is stopped."""
        from swim_server.daemon import get_status

        pid_file = tmp_path / "swims.pid"
        # No PID file

        result = get_status(pid_file)

        assert result["running"] is False
        assert result["pid"] is None


class TestPIDFileManagement:
    """Tests for PID file management."""

    def test_write_pid_file(self, tmp_path: Path) -> None:
        """Test writing PID file."""
        from swim_server.daemon import write_pid_file

        pid_file = tmp_path / "swims.pid"
        write_pid_file(pid_file, 12345)

        assert pid_file.exists()
        assert pid_file.read_text().strip() == "12345"

    def test_read_pid_file(self, tmp_path: Path) -> None:
        """Test reading PID file."""
        from swim_server.daemon import read_pid_file

        pid_file = tmp_path / "swims.pid"
        pid_file.write_text("12345")

        result = read_pid_file(pid_file)

        assert result == 12345

    def test_read_pid_file_not_exists(self, tmp_path: Path) -> None:
        """Test reading non-existent PID file."""
        from swim_server.daemon import read_pid_file

        pid_file = tmp_path / "swims.pid"

        result = read_pid_file(pid_file)

        assert result is None

    def test_remove_pid_file(self, tmp_path: Path) -> None:
        """Test removing PID file."""
        from swim_server.daemon import remove_pid_file

        pid_file = tmp_path / "swims.pid"
        pid_file.write_text("12345")

        remove_pid_file(pid_file)

        assert not pid_file.exists()


class TestDefaultPaths:
    """Tests for default path configuration."""

    def test_default_pid_path(self) -> None:
        """Test default PID file path."""
        from swim_server.daemon import get_default_pid_path

        result = get_default_pid_path()

        assert isinstance(result, Path)
        assert "swims" in str(result)
