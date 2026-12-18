"""Tests for ``swim plugin`` (list/install/remove/reload/status)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from swim.commands import plugin as plugin_mod
from swim.core.swims_client import SwimsClientError

SERVER = SimpleNamespace(alias="gpu1", address="10.0.0.5", port=22, user="ops", ssh_key=None)
PROJECT = SimpleNamespace(name="lab")


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture(autouse=True)
def _config():
    with (
        patch.object(plugin_mod, "load_config", return_value=MagicMock()),
        patch.object(plugin_mod, "find_server", return_value=(PROJECT, SERVER)),
        patch.object(plugin_mod, "resolve_swims_port", return_value=8018),
    ):
        yield


@pytest.fixture
def client():
    with patch.object(plugin_mod, "SwimsClient") as cls:
        yield cls.return_value


@pytest.fixture
def ssh():
    """Patch the lazily imported SSH connection and keyring lookup."""
    conn = MagicMock()
    conn.execute.return_value = SimpleNamespace(stdout="/home/ops/.config/swim/plugins\n")
    cm = MagicMock()
    cm.__enter__.return_value = conn
    with (
        patch("swim.core.ssh.SSHConnection", return_value=cm) as cls,
        patch("swim.core.keyring_manager.get_credential", return_value="pw"),
    ):
        conn.cls = cls
        yield conn


@pytest.mark.parametrize("cmd", [["list", "nope"], ["reload", "nope"], ["status", "nope"]])
def test_unknown_server_exits_1(runner: CliRunner, cmd: list[str]) -> None:
    with patch.object(plugin_mod, "find_server", return_value=None):
        result = runner.invoke(plugin_mod.plugin_cmd, cmd)
    assert result.exit_code == 1


class TestList:
    def test_lists_plugins(self, runner: CliRunner, client) -> None:
        client.list_plugins.return_value = {
            "plugins": [{"name": "inference", "version": "2.0", "description": "llm", "command_count": 4}]
        }
        result = runner.invoke(plugin_mod.plugin_cmd, ["list", "gpu1"])
        assert result.exit_code == 0
        assert "inference" in result.output and "v2.0" in result.output

    def test_empty(self, runner: CliRunner, client) -> None:
        client.list_plugins.return_value = {"plugins": []}
        result = runner.invoke(plugin_mod.plugin_cmd, ["list", "gpu1"])
        assert result.exit_code == 0
        assert "No plugins loaded" in result.output

    def test_client_error_exits_1(self, runner: CliRunner, client) -> None:
        client.list_plugins.side_effect = SwimsClientError("refused")
        assert runner.invoke(plugin_mod.plugin_cmd, ["list", "gpu1"]).exit_code == 1


class TestReload:
    def test_ok(self, runner: CliRunner, client) -> None:
        client.reload_plugins.return_value = {"loaded_count": 2, "failed_count": 0}
        result = runner.invoke(plugin_mod.plugin_cmd, ["reload", "gpu1"])
        assert result.exit_code == 0
        assert "2 plugin(s) loaded" in result.output

    def test_partial_failure_lists_errors(self, runner: CliRunner, client) -> None:
        client.reload_plugins.return_value = {"loaded_count": 1, "failed_count": 1, "errors": ["bad.py: SyntaxError"]}
        result = runner.invoke(plugin_mod.plugin_cmd, ["reload", "gpu1"])
        assert result.exit_code == 0
        assert "1 failed" in result.output and "bad.py: SyntaxError" in result.output

    def test_client_error_exits_1(self, runner: CliRunner, client) -> None:
        client.reload_plugins.side_effect = SwimsClientError("refused")
        assert runner.invoke(plugin_mod.plugin_cmd, ["reload", "gpu1"]).exit_code == 1


class TestStatus:
    def test_shows_each_plugin(self, runner: CliRunner, client) -> None:
        client.get_health.return_value = {
            "status": "degraded",
            "plugins": [
                {"name": "inference", "status": "healthy", "message": "ok"},
                {"name": "embedding", "status": "unhealthy", "message": "down"},
            ],
        }
        result = runner.invoke(plugin_mod.plugin_cmd, ["status", "gpu1"])
        assert result.exit_code == 0
        assert "degraded" in result.output and "embedding" in result.output
        client.get_health.assert_called_once_with(verbose=True)

    def test_client_error_exits_1(self, runner: CliRunner, client) -> None:
        client.get_health.side_effect = SwimsClientError("refused")
        assert runner.invoke(plugin_mod.plugin_cmd, ["status", "gpu1"]).exit_code == 1


class TestInstall:
    def _plugin(self, tmp_path: Path, meta_name: str | None = "inference") -> Path:
        src = tmp_path / "inference_plugin.py"
        meta = f'PLUGIN_META = {{"name": "{meta_name}", "version": "1"}}\n' if meta_name else ""
        src.write_text(meta + "def x(): pass\n")
        return src

    def test_uploads_under_meta_name_with_manifest_and_reloads(
        self, runner: CliRunner, tmp_path: Path, ssh, client
    ) -> None:
        src = self._plugin(tmp_path)
        src.with_suffix(".toml").write_text("[plugin]\n")
        client.reload_plugins.return_value = {"loaded_count": 1, "failed_count": 0}
        sftp = ssh.sftp.return_value.__enter__.return_value

        result = runner.invoke(plugin_mod.plugin_cmd, ["install", str(src), "gpu1"])

        assert result.exit_code == 0, result.output
        remote = [c.args[1] for c in sftp.put.call_args_list]
        assert remote == [
            "/home/ops/.config/swim/plugins/inference.py",
            "/home/ops/.config/swim/plugins/inference.toml",
        ]
        assert "inference.py installed" in result.output

    def test_falls_back_to_file_stem_and_sighup(self, runner: CliRunner, tmp_path: Path, ssh, client) -> None:
        src = self._plugin(tmp_path, meta_name=None)
        client.reload_plugins.side_effect = SwimsClientError("refused")

        result = runner.invoke(plugin_mod.plugin_cmd, ["install", str(src), "gpu1"])

        assert result.exit_code == 0, result.output
        assert "inference_plugin.py installed" in result.output
        assert any("kill -HUP" in c.args[0] for c in ssh.execute.call_args_list)

    def test_reload_with_failures_warns(self, runner: CliRunner, tmp_path: Path, ssh, client) -> None:
        client.reload_plugins.return_value = {"loaded_count": 0, "failed_count": 1}
        result = runner.invoke(plugin_mod.plugin_cmd, ["install", str(self._plugin(tmp_path)), "gpu1"])
        assert "1 failed" in result.output

    def test_no_reload(self, runner: CliRunner, tmp_path: Path, ssh, client) -> None:
        result = runner.invoke(plugin_mod.plugin_cmd, ["install", str(self._plugin(tmp_path)), "gpu1", "--no-reload"])
        assert result.exit_code == 0
        client.reload_plugins.assert_not_called()

    def test_rejects_meta_name_that_escapes_plugin_dir(self, runner: CliRunner, tmp_path: Path, ssh) -> None:
        src = self._plugin(tmp_path, meta_name="../../.bashrc")
        result = runner.invoke(plugin_mod.plugin_cmd, ["install", str(src), "gpu1"])
        assert result.exit_code == 1
        assert "Invalid plugin name" in result.output
        ssh.cls.assert_not_called()

    def test_missing_credentials_exits_1(self, runner: CliRunner, tmp_path: Path, ssh) -> None:
        with patch("swim.core.keyring_manager.get_credential", return_value=None):
            result = runner.invoke(plugin_mod.plugin_cmd, ["install", str(self._plugin(tmp_path)), "gpu1"])
        assert result.exit_code == 1
        ssh.cls.assert_not_called()

    def test_ssh_failure_exits_1(self, runner: CliRunner, tmp_path: Path, ssh) -> None:
        ssh.cls.side_effect = OSError("no route")
        result = runner.invoke(plugin_mod.plugin_cmd, ["install", str(self._plugin(tmp_path)), "gpu1"])
        assert result.exit_code == 1
        assert "Install failed" in result.output


class TestRemove:
    def test_removes_and_sighups(self, runner: CliRunner, ssh) -> None:
        result = runner.invoke(plugin_mod.plugin_cmd, ["remove", "inference", "gpu1", "-f"])
        assert result.exit_code == 0
        cmds = [c.args[0] for c in ssh.execute.call_args_list]
        assert cmds[0] == "rm -f ~/.config/swim/plugins/inference.py ~/.config/swim/plugins/inference.toml"
        assert "kill -HUP" in cmds[1]

    @pytest.mark.parametrize(
        "name", ["x; rm -rf ~", "$(reboot)", "../../etc/passwd", "a b", "x`id`", "", "-rf"]
    )
    def test_rejects_unsafe_names_before_connecting(self, runner: CliRunner, ssh, name: str) -> None:
        result = runner.invoke(plugin_mod.plugin_cmd, ["remove", "--force", "--", name, "gpu1"])
        assert result.exit_code == 1
        assert "Invalid plugin name" in result.output
        ssh.cls.assert_not_called()

    def test_confirmation_declined_aborts(self, runner: CliRunner, ssh) -> None:
        result = runner.invoke(plugin_mod.plugin_cmd, ["remove", "inference", "gpu1"], input="n\n")
        assert result.exit_code == 1
        ssh.cls.assert_not_called()

    def test_missing_credentials_exits_1(self, runner: CliRunner, ssh) -> None:
        with patch("swim.core.keyring_manager.get_credential", return_value=None):
            result = runner.invoke(plugin_mod.plugin_cmd, ["remove", "inference", "gpu1", "-f"])
        assert result.exit_code == 1

    def test_ssh_failure_exits_1(self, runner: CliRunner, ssh) -> None:
        ssh.cls.side_effect = OSError("no route")
        result = runner.invoke(plugin_mod.plugin_cmd, ["remove", "inference", "gpu1", "-f"])
        assert result.exit_code == 1
        assert "Remove failed" in result.output
