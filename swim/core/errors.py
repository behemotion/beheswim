"""Error codes for Swim CLI.

Provides consistent exit codes for scripting and automation.
"""

from __future__ import annotations

from enum import IntEnum


class ExitCode(IntEnum):
    """Exit codes for swim CLI commands."""

    SUCCESS = 0
    GENERAL_ERROR = 1
    CONNECTION_FAILED = 2
    AUTHENTICATION_FAILED = 3
    NOT_FOUND = 4
    INVALID_CONFIG = 5
    PERMISSION_DENIED = 6
    TIMEOUT = 7
    DEPLOY_FAILED = 8
    PLUGIN_ERROR = 9


__all__ = ["ExitCode"]
