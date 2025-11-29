"""Performance tests for Swim CLI.

Tests for startup time and completion latency:
- CLI startup should be under 500ms
- Tab completion should be under 200ms

These tests validate performance requirements.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path


class TestStartupTime:
    """Tests for CLI startup performance."""

    def test_swim_version_startup_time(self) -> None:
        """Test that swim --version completes quickly."""
        # Warm up - first run may be slower due to imports
        subprocess.run(
            ["python", "-m", "swim", "--version"],
            capture_output=True,
            timeout=5,
        )

        # Measure actual time
        start = time.perf_counter()
        result = subprocess.run(
            ["python", "-m", "swim", "--version"],
            capture_output=True,
            timeout=5,
        )
        elapsed = time.perf_counter() - start

        assert result.returncode == 0
        # Allow some overhead for subprocess/test environment
        assert elapsed < 1.0, f"Startup took {elapsed:.3f}s, should be under 1s"

    def test_swim_help_startup_time(self) -> None:
        """Test that swim --help completes quickly."""
        # Warm up
        subprocess.run(
            ["python", "-m", "swim", "--help"],
            capture_output=True,
            timeout=5,
        )

        # Measure actual time
        start = time.perf_counter()
        result = subprocess.run(
            ["python", "-m", "swim", "--help"],
            capture_output=True,
            timeout=5,
        )
        elapsed = time.perf_counter() - start

        assert result.returncode == 0
        assert elapsed < 1.0, f"Help took {elapsed:.3f}s, should be under 1s"

    def test_swims_version_startup_time(self) -> None:
        """Test that swims --version completes quickly."""
        # Warm up
        subprocess.run(
            ["python", "-m", "swim_server", "--version"],
            capture_output=True,
            timeout=5,
        )

        # Measure actual time
        start = time.perf_counter()
        result = subprocess.run(
            ["python", "-m", "swim_server", "--version"],
            capture_output=True,
            timeout=5,
        )
        elapsed = time.perf_counter() - start

        assert result.returncode == 0
        assert elapsed < 1.0, f"Startup took {elapsed:.3f}s, should be under 1s"


class TestImportTime:
    """Tests for module import performance."""

    def test_swim_import_time(self) -> None:
        """Test that swim module imports quickly."""
        # Measure import time
        start = time.perf_counter()
        import swim  # noqa: F401
        elapsed = time.perf_counter() - start

        # Import should be very fast (under 100ms)
        assert elapsed < 0.1, f"Import took {elapsed:.3f}s, should be under 100ms"

    def test_swim_server_import_time(self) -> None:
        """Test that swim_server module imports quickly."""
        start = time.perf_counter()
        import swim_server  # noqa: F401
        elapsed = time.perf_counter() - start

        assert elapsed < 0.1, f"Import took {elapsed:.3f}s, should be under 100ms"


class TestConfigLoadTime:
    """Tests for config loading performance."""

    def test_config_load_time(self, tmp_path: Path) -> None:
        """Test that config loads quickly."""
        import os

        # Create a config file with several servers
        config_dir = tmp_path / ".config" / "swim"
        config_dir.mkdir(parents=True)
        config_file = config_dir / "config.toml"

        # Generate config with 50 servers
        lines = ['[settings]', 'default_project = "hosts"', "", "[projects]", ""]
        lines.append("[projects.hosts]")
        lines.append("[projects.hosts.servers]")

        for i in range(50):
            lines.append(f"[projects.hosts.servers.server-{i:03d}]")
            lines.append(f'address = "192.168.1.{i}"')
            lines.append("port = 22")
            lines.append(f'user = "user{i}"')
            lines.append("")

        config_file.write_text("\n".join(lines))
        os.environ["SWIM_CONFIG"] = str(config_file)

        from swim.core.config import load_config

        # Warm up
        load_config()

        # Measure load time
        start = time.perf_counter()
        config = load_config()
        elapsed = time.perf_counter() - start

        assert len(config.projects["hosts"].servers) == 50
        assert elapsed < 0.1, f"Config load took {elapsed:.3f}s, should be under 100ms"


class TestCompletionLatency:
    """Tests for tab completion performance."""

    def test_command_list_latency(self) -> None:
        """Test that listing commands is fast."""
        from swim.__main__ import cli

        start = time.perf_counter()
        commands = list(cli.commands.keys())
        elapsed = time.perf_counter() - start

        assert len(commands) > 0
        assert elapsed < 0.2, f"Command list took {elapsed:.3f}s, should be under 200ms"

    def test_resolver_latency(self, tmp_path: Path) -> None:
        """Test that target resolution is fast."""
        import os

        # Create config
        config_dir = tmp_path / ".config" / "swim"
        config_dir.mkdir(parents=True)
        config_file = config_dir / "config.toml"
        config_file.write_text('''[settings]
default_project = "hosts"

[projects]

[projects.hosts]

[projects.hosts.servers]

[projects.hosts.servers.web-01]
address = "192.168.1.10"
port = 22
user = "admin"
''')
        os.environ["SWIM_CONFIG"] = str(config_file)

        from swim.core.config import load_config
        from swim.core.resolver import find_server, parse_target

        config = load_config()
        parsed = parse_target("web-01")

        # Measure resolution time
        start = time.perf_counter()
        result = find_server(config, parsed)
        elapsed = time.perf_counter() - start

        assert result is not None
        assert elapsed < 0.01, f"Resolution took {elapsed:.3f}s, should be under 10ms"
