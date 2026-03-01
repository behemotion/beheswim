"""Tests for swim plugin command group."""
from click.testing import CliRunner


def test_plugin_list_command_exists():
    """swim plugin list is a valid command."""
    from swim.commands.plugin import plugin_cmd
    runner = CliRunner()
    result = runner.invoke(plugin_cmd, ["--help"])
    assert result.exit_code == 0
    assert "list" in result.output


def test_plugin_list_shows_error_without_target():
    """swim plugin list requires a target argument."""
    from swim.commands.plugin import plugin_cmd
    runner = CliRunner()
    result = runner.invoke(plugin_cmd, ["list"])
    # Requires a target argument — should fail or show usage
    assert result.exit_code != 0 or "target" in result.output.lower() or "Error" in result.output


def test_plugin_install_requires_file_and_target():
    """swim plugin install has FILE and TARGET arguments."""
    from swim.commands.plugin import plugin_cmd
    runner = CliRunner()
    result = runner.invoke(plugin_cmd, ["install", "--help"])
    output = result.output.lower()
    assert "file" in output or "FILE" in result.output
    assert "target" in output or "TARGET" in result.output


def test_plugin_commands_registered():
    """plugin_cmd has all required subcommands."""
    from swim.commands.plugin import plugin_cmd
    sub_names = list(plugin_cmd.list_commands(None))
    assert "list" in sub_names
    assert "install" in sub_names
    assert "remove" in sub_names
    assert "reload" in sub_names
    assert "status" in sub_names


def test_plugin_cmd_registered_in_cli():
    """plugin_cmd is registered in the main CLI."""
    import click

    from swim.commands import register_commands

    @click.group()
    def cli():
        pass

    register_commands(cli)
    assert "plugin" in cli.commands
