"""Tests for daemon management functionality."""

from __future__ import annotations

import tempfile
from pathlib import Path

from swim_server.daemon import (
    DaemonError,
    get_config_port,
    get_default_pid_path,
    get_plugin_dir,
    is_running,
    read_pid_file,
    remove_pid_file,
    write_pid_file,
)


class TestPidFileManagement:
    """Tests for PID file management."""

    def test_write_and_read_pid_file(self) -> None:
        """Test writing and reading PID file."""
        with tempfile.NamedTemporaryFile(delete=False) as f:
            pid_file = Path(f.name)

        try:
            write_pid_file(pid_file, 12345)
            pid = read_pid_file(pid_file)
            assert pid == 12345
        finally:
            remove_pid_file(pid_file)

    def test_read_nonexistent_pid_file(self) -> None:
        """Test reading non-existent PID file returns None."""
        pid_file = Path("/tmp/nonexistent_pid_file_12345.pid")
        pid = read_pid_file(pid_file)
        assert pid is None

    def test_remove_nonexistent_pid_file(self) -> None:
        """Test removing non-existent PID file doesn't error."""
        pid_file = Path("/tmp/nonexistent_pid_file_12345.pid")
        remove_pid_file(pid_file)  # Should not raise

    def test_is_running_with_stale_pid(self) -> None:
        """Test is_running handles stale PID files."""
        with tempfile.NamedTemporaryFile(delete=False) as f:
            pid_file = Path(f.name)

        try:
            # Write a PID that doesn't exist
            write_pid_file(pid_file, 99999)
            assert not is_running(pid_file)
        finally:
            remove_pid_file(pid_file)

    def test_default_pid_path(self) -> None:
        """Test default PID file path."""
        pid_path = get_default_pid_path()
        assert pid_path == Path("/tmp/swims.pid")


class TestPluginDirectory:
    """Tests for plugin directory handling."""

    def test_get_plugin_dir_path(self) -> None:
        """Test plugin directory path."""
        plugin_dir = get_plugin_dir()
        assert ".config" in str(plugin_dir)
        assert "swim" in str(plugin_dir)
        assert "plugins" in str(plugin_dir)

    def test_plugin_dir_creation(self) -> None:
        """Test plugin directory can be created."""
        plugin_dir = get_plugin_dir()
        # Just verify the path is valid
        assert plugin_dir.parent.exists() or plugin_dir.parent.parent.exists()


class TestConfigPort:
    """Tests for config port reading."""

    def test_get_config_port_default(self) -> None:
        """Test get_config_port returns default when no config."""
        # This test verifies the function doesn't crash
        port = get_config_port()
        assert isinstance(port, int)
        assert port > 0


class TestDaemonError:
    """Tests for DaemonError exceptions."""

    def test_daemon_error_message(self) -> None:
        """Test DaemonError preserves message."""
        error = DaemonError("Test error message")
        assert "Test error message" in str(error)

    def test_daemon_error_inheritance(self) -> None:
        """Test DaemonError inherits from Exception."""
        error = DaemonError("Test")
        assert isinstance(error, Exception)
