"""Tests for inference plugin commands."""

from __future__ import annotations

from swim_server.plugins.examples.inference_plugin import COMMANDS


class TestInferencePluginCommands:
    """Tests for inference plugin commands."""

    def test_commands_dict_exists(self) -> None:
        """Test COMMANDS dict is defined."""
        assert COMMANDS is not None
        assert isinstance(COMMANDS, dict)

    def test_status_command_exists(self) -> None:
        """Test status command exists."""
        assert "status" in COMMANDS

    def test_status_command_has_execute(self) -> None:
        """Test status command has execute function."""
        assert "execute" in COMMANDS["status"]
        assert callable(COMMANDS["status"]["execute"])

    def test_list_models_command_exists(self) -> None:
        """Test list_models command exists."""
        assert "list_models" in COMMANDS

    def test_switch_command_exists(self) -> None:
        """Test switch command exists."""
        assert "switch" in COMMANDS

    def test_switch_command_requires_model_arg(self) -> None:
        """Test switch command requires model argument."""
        args = COMMANDS["switch"]["arguments"]
        model_arg = next((a for a in args if a["name"] == "model"), None)
        assert model_arg is not None
        assert model_arg["required"] is True

    def test_sleep_command_exists(self) -> None:
        """Test sleep command exists."""
        assert "sleep" in COMMANDS

    def test_start_command_exists(self) -> None:
        """Test start command exists."""
        assert "start" in COMMANDS

    def test_gpu_memory_command_exists(self) -> None:
        """Test gpu_memory command exists."""
        assert "gpu_memory" in COMMANDS

    def test_switch_command_timeout_override(self) -> None:
        """Test switch command has timeout override."""
        assert "timeout_override" in COMMANDS["switch"]
        assert COMMANDS["switch"]["timeout_override"] == 600


class TestInferencePluginConfig:
    """Tests for inference plugin configuration."""

    def test_config_schema_exists(self) -> None:
        """Test CONFIG_SCHEMA is defined."""
        from swim_server.plugins.examples.inference_plugin import CONFIG_SCHEMA

        assert CONFIG_SCHEMA is not None
        assert "llama_port" in CONFIG_SCHEMA
        assert "model_conf" in CONFIG_SCHEMA

    def test_config_schema_llama_port_default(self) -> None:
        """Test llama_port has default value."""
        from swim_server.plugins.examples.inference_plugin import CONFIG_SCHEMA

        assert CONFIG_SCHEMA["llama_port"]["default"] == 3340

    def test_config_schema_model_conf_default(self) -> None:
        """Test model_conf has default value."""
        from swim_server.plugins.examples.inference_plugin import CONFIG_SCHEMA

        assert "llama-model.conf" in CONFIG_SCHEMA["model_conf"]["default"]
