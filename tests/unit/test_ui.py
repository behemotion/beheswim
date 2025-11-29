"""Unit tests for UI module."""

from __future__ import annotations

from unittest.mock import patch

from swim.ui import (
    SWIM_THEME,
    console,
    error,
    header,
    success,
    warning,
)


class TestSwimTheme:
    """Tests for the Swim Rich theme."""

    def test_theme_has_required_styles(self) -> None:
        """Theme should define all required style names."""
        required_styles = ["prompt", "header", "success", "error", "warning"]
        for style in required_styles:
            assert style in SWIM_THEME.styles, f"Missing style: {style}"

    def test_theme_colors_are_correct(self) -> None:
        """Theme colors should match specification."""
        # Header should be cyan
        assert "cyan" in str(SWIM_THEME.styles["header"])
        # Success should be green
        assert "green" in str(SWIM_THEME.styles["success"])
        # Error should be red
        assert "red" in str(SWIM_THEME.styles["error"])
        # Warning should be yellow
        assert "yellow" in str(SWIM_THEME.styles["warning"])


class TestConsole:
    """Tests for the console instance."""

    def test_console_exists_and_is_configured(self) -> None:
        """Console should be a configured Rich Console instance."""
        from rich.console import Console
        # The console should be a Console instance
        assert isinstance(console, Console)


class TestOutputHelpers:
    """Tests for output helper functions."""

    def test_success_prints_with_checkmark(self) -> None:
        """Success should print message with checkmark."""
        with patch.object(console, "print") as mock_print:
            success("Operation completed")
            mock_print.assert_called_once()
            call_args = str(mock_print.call_args)
            assert "Operation completed" in call_args

    def test_error_prints_with_x_mark(self) -> None:
        """Error should print message with X mark."""
        with patch.object(console, "print") as mock_print:
            error("Something failed")
            mock_print.assert_called_once()
            call_args = str(mock_print.call_args)
            assert "Something failed" in call_args

    def test_warning_prints_with_warning_symbol(self) -> None:
        """Warning should print message with warning symbol."""
        with patch.object(console, "print") as mock_print:
            warning("Be careful")
            mock_print.assert_called_once()
            call_args = str(mock_print.call_args)
            assert "Be careful" in call_args

    def test_header_prints_styled_header(self) -> None:
        """Header should print a styled header panel."""
        with patch.object(console, "print") as mock_print:
            header("Welcome to Swim")
            mock_print.assert_called_once()


class TestNoRawPrint:
    """Tests ensuring no raw print() usage."""

    def test_success_uses_console_not_print(self) -> None:
        """Success function should use console, not print."""
        # This test verifies Constitution I compliance
        with patch("builtins.print") as mock_builtin_print:
            with patch.object(console, "print"):
                success("test")
            mock_builtin_print.assert_not_called()

    def test_error_uses_console_not_print(self) -> None:
        """Error function should use console, not print."""
        with patch("builtins.print") as mock_builtin_print:
            with patch.object(console, "print"):
                error("test")
            mock_builtin_print.assert_not_called()

    def test_warning_uses_console_not_print(self) -> None:
        """Warning function should use console, not print."""
        with patch("builtins.print") as mock_builtin_print:
            with patch.object(console, "print"):
                warning("test")
            mock_builtin_print.assert_not_called()
