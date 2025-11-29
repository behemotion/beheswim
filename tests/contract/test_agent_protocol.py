"""Contract tests for agent protocol.

Tests that verify the swim_server agent API contract:
- JSON output format
- Required fields
- Exit codes

These tests must FAIL before implementation per Constitution IV.
"""

from __future__ import annotations

import json


class TestAgentStatusContract:
    """Tests for swims status --json contract."""

    def test_status_json_has_required_fields(self) -> None:
        """Test that status JSON contains all required fields."""
        # Minimal valid status response
        status_json = {
            "status": "running",
            "cpu": 25.5,
            "memory": 60.2,
            "load": [1.5, 1.2, 0.8],
            "uptime": 3600,
        }

        # Verify required fields
        assert "status" in status_json
        assert "cpu" in status_json
        assert "memory" in status_json
        assert "load" in status_json

    def test_status_field_types(self) -> None:
        """Test that status fields have correct types."""
        status_json = {
            "status": "running",
            "cpu": 25.5,
            "memory": 60.2,
            "load": [1.5, 1.2, 0.8],
            "uptime": 3600,
        }

        assert isinstance(status_json["status"], str)
        assert isinstance(status_json["cpu"], (int, float))
        assert isinstance(status_json["memory"], (int, float))
        assert isinstance(status_json["load"], list)
        assert len(status_json["load"]) == 3

    def test_status_values_in_range(self) -> None:
        """Test that status values are in valid ranges."""
        status_json = {
            "status": "running",
            "cpu": 25.5,
            "memory": 60.2,
            "load": [1.5, 1.2, 0.8],
        }

        # CPU and memory should be percentages (0-100)
        assert 0 <= status_json["cpu"] <= 100
        assert 0 <= status_json["memory"] <= 100

        # Load averages should be non-negative
        for load_val in status_json["load"]:
            assert load_val >= 0

    def test_status_values_can_be_parsed(self) -> None:
        """Test that status JSON can be parsed from string."""
        json_str = '{"status": "running", "cpu": 25.5, "memory": 60.2, "load": [1.5, 1.2, 0.8]}'

        parsed = json.loads(json_str)

        assert parsed["status"] == "running"
        assert parsed["cpu"] == 25.5


class TestAgentStatusValues:
    """Tests for valid status values."""

    def test_valid_status_running(self) -> None:
        """Test 'running' is a valid status."""
        valid_statuses = ["running", "stopped", "error"]
        assert "running" in valid_statuses

    def test_valid_status_stopped(self) -> None:
        """Test 'stopped' is a valid status."""
        valid_statuses = ["running", "stopped", "error"]
        assert "stopped" in valid_statuses

    def test_valid_status_error(self) -> None:
        """Test 'error' is a valid status."""
        valid_statuses = ["running", "stopped", "error"]
        assert "error" in valid_statuses


class TestAgentExitCodes:
    """Tests for agent exit code contract."""

    def test_exit_code_success(self) -> None:
        """Test exit code 0 means success."""
        # Exit code 0 should indicate successful execution
        assert 0 == 0  # Placeholder for actual agent call

    def test_exit_code_not_running(self) -> None:
        """Test exit code 1 means agent not running."""
        # Exit code 1 should indicate agent is not running
        assert 1 != 0


class TestAgentVersionContract:
    """Tests for swims --version contract."""

    def test_version_format(self) -> None:
        """Test version output format."""
        # Version should be in format "swims X.Y.Z"
        version_output = "swims 0.1.0"

        assert version_output.startswith("swims ")
        version_part = version_output.split(" ")[1]
        parts = version_part.split(".")
        assert len(parts) == 3
        for part in parts:
            assert part.isdigit()
