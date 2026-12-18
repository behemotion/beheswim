"""Characterization tests for the ``swims`` host-agent CLI (start/stop/status)."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import click
import pytest
from click.testing import CliRunner

from swim_server import cli as swims_cli
from swim_server.daemon import DaemonError

PID = Path("/tmp/test-swims.pid")
METRICS = {"cpu": 12.5, "memory": 40.0, "load": [0.5, 0.25, 0.125], "status": "ok"}


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture(autouse=True)
def _pid_path():
    with patch.object(swims_cli, "get_default_pid_path", return_value=PID):
        yield


class TestStart:
    def test_refuses_when_already_running(self, runner: CliRunner) -> None:
        with (
            patch.object(swims_cli, "is_running", return_value=True),
            patch.object(swims_cli, "start_foreground") as start,
        ):
            result = runner.invoke(swims_cli.start_cmd, [])
        assert result.exit_code == 1
        assert "already running" in result.output
        start.assert_not_called()

    @pytest.mark.parametrize("args", [[], ["--foreground"]])
    def test_starts_on_requested_port(self, runner: CliRunner, args: list[str]) -> None:
        with (
            patch.object(swims_cli, "is_running", return_value=False),
            patch.object(swims_cli, "start_foreground") as start,
        ):
            result = runner.invoke(swims_cli.start_cmd, [*args, "--port", "9100"])
        assert result.exit_code == 0
        start.assert_called_once_with(PID, port=9100)

    def test_default_port_is_8018(self, runner: CliRunner) -> None:
        with (
            patch.object(swims_cli, "is_running", return_value=False),
            patch.object(swims_cli, "start_foreground") as start,
        ):
            runner.invoke(swims_cli.start_cmd, ["-f"])
        start.assert_called_once_with(PID, port=8018)

    @pytest.mark.parametrize("args", [[], ["--foreground"]])
    def test_daemon_error_exits_1(self, runner: CliRunner, args: list[str]) -> None:
        with (
            patch.object(swims_cli, "is_running", return_value=False),
            patch.object(swims_cli, "start_foreground", side_effect=DaemonError("port busy")),
        ):
            result = runner.invoke(swims_cli.start_cmd, args)
        assert result.exit_code == 1
        assert "Error: port busy" in result.output

    @pytest.mark.parametrize("args", [[], ["--foreground"]])
    def test_keyboard_interrupt_stops_cleanly(self, runner: CliRunner, args: list[str]) -> None:
        with (
            patch.object(swims_cli, "is_running", return_value=False),
            patch.object(swims_cli, "start_foreground", side_effect=KeyboardInterrupt),
        ):
            result = runner.invoke(swims_cli.start_cmd, args)
        assert result.exit_code == 0
        assert "Stopping..." in result.output


class TestStop:
    def test_stops(self, runner: CliRunner) -> None:
        with patch.object(swims_cli, "stop") as stop:
            result = runner.invoke(swims_cli.stop_cmd, [])
        assert result.exit_code == 0
        assert "Agent stopped" in result.output
        stop.assert_called_once_with(PID)

    def test_error_exits_1(self, runner: CliRunner) -> None:
        with patch.object(swims_cli, "stop", side_effect=DaemonError("not running")):
            result = runner.invoke(swims_cli.stop_cmd, [])
        assert result.exit_code == 1
        assert "Error: not running" in result.output


class TestStatus:
    def test_running_text(self, runner: CliRunner) -> None:
        with (
            patch.object(swims_cli, "get_status", return_value={"running": True, "pid": 42}),
            patch.object(swims_cli, "collect_all", return_value=dict(METRICS)),
        ):
            result = runner.invoke(swims_cli.status_cmd, [])
        assert result.exit_code == 0
        assert "running (PID: 42)" in result.output
        assert "CPU: 12.5%" in result.output
        assert "Load: 0.50, 0.25, 0.12" in result.output

    def test_stopped_text_exits_1(self, runner: CliRunner) -> None:
        with patch.object(swims_cli, "get_status", return_value={"running": False, "pid": None}):
            result = runner.invoke(swims_cli.status_cmd, [])
        assert result.exit_code == 1
        assert "not running" in result.output

    def test_running_json_carries_metrics_and_pid(self, runner: CliRunner) -> None:
        with (
            patch.object(swims_cli, "get_status", return_value={"running": True, "pid": 42}),
            patch.object(swims_cli, "collect_all", return_value=dict(METRICS)),
        ):
            result = runner.invoke(swims_cli.status_cmd, ["--json"])
        assert result.exit_code == 0
        assert json.loads(result.output) == {**METRICS, "pid": 42}

    def test_stopped_json_exits_0(self, runner: CliRunner) -> None:
        """Current behaviour: a stopped agent still exits 0 under --json.

        ``swim health --ssh`` (Tier 2) treats exit 0 + parseable JSON as
        "Agent: Running", which is why it reported a stopped abraxas as running.
        Pinned here so a fix is a visible, deliberate change.
        """
        with patch.object(swims_cli, "get_status", return_value={"running": False, "pid": None}):
            result = runner.invoke(swims_cli.status_cmd, ["--json"])
        assert result.exit_code == 0
        assert json.loads(result.output) == {"status": "stopped", "running": False, "pid": None}


def test_register_commands_adds_all_three() -> None:
    group = click.Group("swims")
    swims_cli.register_commands(group)
    assert set(group.commands) == {"start", "stop", "status"}
