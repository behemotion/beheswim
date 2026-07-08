"""Tests for hello plugin example."""

from __future__ import annotations

from swim_server.plugins.examples.hello_plugin import COMMANDS, PLUGIN_META


class TestHelloPluginMeta:
    """Tests for hello plugin metadata."""

    def test_plugin_meta_exists(self) -> None:
        """Test PLUGIN_META is defined."""
        assert PLUGIN_META is not None

    def test_plugin_meta_has_name(self) -> None:
        """Test PLUGIN_META has name."""
        assert PLUGIN_META["name"] == "hello"

    def test_plugin_meta_has_version(self) -> None:
        """Test PLUGIN_META has version."""
        assert "version" in PLUGIN_META

    def test_plugin_meta_has_description(self) -> None:
        """Test PLUGIN_META has description."""
        assert "description" in PLUGIN_META


class TestHelloPluginCommands:
    """Tests for hello plugin commands."""

    def test_commands_dict_exists(self) -> None:
        """Test COMMANDS dict is defined."""
        assert COMMANDS is not None
        assert isinstance(COMMANDS, dict)

    def test_greet_command_exists(self) -> None:
        """Test greet command exists."""
        assert "greet" in COMMANDS

    def test_greet_command_has_description(self) -> None:
        """Test greet command has description."""
        assert "description" in COMMANDS["greet"]

    def test_greet_command_has_execute(self) -> None:
        """Test greet command has execute function."""
        assert "execute" in COMMANDS["greet"]
        assert callable(COMMANDS["greet"]["execute"])

    def test_greet_execute_returns_result(self) -> None:
        """Test greet execute returns CommandResult."""
        from swim_server.plugins.base import CommandResult

        result = COMMANDS["greet"]["execute"]()
        assert isinstance(result, CommandResult)
        assert result.success
        assert "Hello, World!" in result.message

    def test_greet_with_name(self) -> None:
        """Test greet with custom name."""
        from swim_server.plugins.base import CommandResult

        result = COMMANDS["greet"]["execute"](name="TestUser")
        assert isinstance(result, CommandResult)
        assert result.success
        assert "Hello, TestUser!" in result.message
