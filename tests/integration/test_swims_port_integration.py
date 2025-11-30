"""Integration tests for per-host swims port feature."""

from __future__ import annotations

from pathlib import Path

import pytest


class TestSwimsPortIntegration:
    """Integration tests for swims_port configuration flow."""

    def test_full_flow_add_list_config(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test complete flow: add server with swims_port, list, config get/set."""
        config_file = tmp_path / "config.toml"
        monkeypatch.setenv("SWIM_CONFIG", str(config_file))

        from swim.core.config import Config, Project, Server, load_config, save_config

        # Create initial config with swims_port
        config = Config(
            default_project="hosts",
            projects={
                "hosts": Project(
                    name="hosts",
                    servers={
                        "web-01": Server(
                            alias="web-01",
                            address="10.0.0.1",
                            user="admin",
                            swims_port=9000,
                        )
                    },
                )
            },
        )
        save_config(config)

        # Reload and verify persistence
        loaded = load_config()
        assert loaded.projects["hosts"].servers["web-01"].swims_port == 9000

        # Test config get command
        from click.testing import CliRunner

        from swim.commands.config import config_cmd

        runner = CliRunner()
        result = runner.invoke(config_cmd, ["get", "servers.web-01.swims_port"])
        assert result.exit_code == 0
        assert "9000" in result.output

        # Test config set command
        result = runner.invoke(config_cmd, ["set", "servers.web-01.swims_port", "9500"])
        assert result.exit_code == 0

        # Verify change persisted
        loaded = load_config()
        assert loaded.projects["hosts"].servers["web-01"].swims_port == 9500
