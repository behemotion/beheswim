"""Integration tests for plugin execution.

End-to-end tests for plugin loading, health checks, and command execution.
"""

import pytest


class TestPluginReload:
    """Integration tests for plugin hot-reload."""

    def test_sighup_triggers_plugin_reload(self) -> None:
        """Test SIGHUP triggers plugin reload (T067a)."""
        pytest.skip("Not implemented yet")

    def test_hot_reload_does_not_drop_active_requests(self) -> None:
        """Test hot-reload does not drop active health requests (T067b)."""
        pytest.skip("Not implemented yet")
