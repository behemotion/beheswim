"""Extended tests for daemon functionality."""

from __future__ import annotations

import pytest

from swim_server.daemon import (
    DaemonError,
    get_status,
    read_pid_file,
    remove_pid_file,
    write_pid_file,
)


class TestDaemonStatus:
    """Tests for daemon status checking."""

    def test_get_status_not_running(self, tmp_path) -> None:
        """Test get_status when daemon not running."""
        pid_file = tmp_path / "test.pid"
        status = get_status(pid_file)
        assert status["running"] is False
        assert status["pid"] is None

    def test_get_status_with_stale_pid(self, tmp_path) -> None:
        """Test get_status with stale PID file."""
        pid_file = tmp_path / "test.pid"
        write_pid_file(pid_file, 99999)  # Non-existent PID
        status = get_status(pid_file)
        assert status["running"] is False
        assert status["pid"] is None


class TestPidFileOperations:
    """Tests for PID file operations."""

    def test_write_pid_creates_file(self, tmp_path) -> None:
        """Test writing PID creates file."""
        pid_file = tmp_path / "test.pid"
        write_pid_file(pid_file, 12345)
        assert pid_file.exists()
        assert pid_file.read_text() == "12345"

    def test_read_pid_from_nonexistent_file(self, tmp_path) -> None:
        """Test reading PID from non-existent file."""
        pid_file = tmp_path / "nonexistent.pid"
        pid = read_pid_file(pid_file)
        assert pid is None

    def test_remove_pid_from_nonexistent_file(self, tmp_path) -> None:
        """Test removing non-existent PID file doesn't error."""
        pid_file = tmp_path / "nonexistent.pid"
        remove_pid_file(pid_file)  # Should not raise

    def test_overwrite_pid_file(self, tmp_path) -> None:
        """Test overwriting PID file."""
        pid_file = tmp_path / "test.pid"
        write_pid_file(pid_file, 11111)
        write_pid_file(pid_file, 22222)
        assert read_pid_file(pid_file) == 22222


class TestDaemonErrorTypes:
    """Tests for daemon error handling."""

    def test_daemon_error_with_message(self) -> None:
        """Test DaemonError preserves message."""
        error = DaemonError("Custom error message")
        assert str(error) == "Custom error message"

    def test_daemon_error_is_exception(self) -> None:
        """Test DaemonError is Exception subclass."""
        error = DaemonError("Test")
        assert isinstance(error, Exception)

    def test_daemon_error_can_be_raised(self) -> None:
        """Test DaemonError can be raised."""
        with pytest.raises(DaemonError):
            raise DaemonError("Test error")
