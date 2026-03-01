"""Tests for cooperative cancellation via threading.Event _cancel parameter."""
import textwrap

import pytest

from swim_server.plugins.registry import PluginRegistry


@pytest.fixture
def cancellable_plugin(tmp_path):
    (tmp_path / "canc.py").write_text(textwrap.dedent("""
        import threading, time
        from swim_server.plugins.base import CommandResult

        PLUGIN_META = {"name": "canc", "version": "1.0.0", "description": "cancellation test"}

        _was_cancelled = False

        def slow_cmd(_cancel: threading.Event | None = None) -> CommandResult:
            global _was_cancelled
            for _ in range(30):
                if _cancel and _cancel.is_set():
                    _was_cancelled = True
                    return CommandResult(success=False, message="Cancelled", exit_code=130)
                time.sleep(0.1)
            return CommandResult(success=True, message="Finished")

        def was_cancelled() -> bool:
            return _was_cancelled

        COMMANDS = {
            "slow": {
                "description": "Slow cancellable command",
                "arguments": [],
                "execute": slow_cmd,
                "timeout_override": 0.5,
            }
        }
    """))
    return tmp_path


def test_cancel_event_set_on_timeout(cancellable_plugin):
    """When command times out, _cancel event is set and plugin detects it."""
    registry = PluginRegistry(plugin_dir=cancellable_plugin, plugins_config={})
    registry.reload_all()
    result = registry.execute_command("canc", "slow", {})
    assert result.success is False
    # Plugin should have detected cancellation
    mod = registry.get("canc").module
    assert mod.was_cancelled() is True


def test_non_cancellable_command_unaffected(tmp_path):
    """Commands without _cancel param still work normally."""
    (tmp_path / "plain.py").write_text(textwrap.dedent("""
        from swim_server.plugins.base import CommandResult
        PLUGIN_META = {"name": "plain2", "version": "1.0.0", "description": "plain"}
        def fast_cmd() -> CommandResult:
            return CommandResult(success=True, message="done")
        COMMANDS = {"fast": {"description": "fast", "arguments": [], "execute": fast_cmd}}
    """))
    registry = PluginRegistry(plugin_dir=tmp_path, plugins_config={})
    registry.reload_all()
    result = registry.execute_command("plain2", "fast", {})
    assert result.success is True
