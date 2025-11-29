"""Shared test fixtures for Swim test suite."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest


@pytest.fixture
def temp_config_dir(tmp_path: Path) -> Path:
    """Create a temporary config directory for testing.

    Returns:
        Path to the temporary config directory.
    """
    config_dir = tmp_path / ".config" / "swim"
    config_dir.mkdir(parents=True)
    return config_dir


@pytest.fixture
def temp_config_file(temp_config_dir: Path) -> Path:
    """Create a temporary config file with sample data.

    Returns:
        Path to the temporary config file.
    """
    config_file = temp_config_dir / "config.toml"
    config_file.write_text('''[settings]
default_project = "hosts"

[projects]

[projects.hosts]

[projects.hosts.servers]

[projects.hosts.servers.web-01]
address = "192.168.1.10"
port = 22
user = "admin"

[projects.hosts.servers.db-01]
address = "192.168.1.20"
port = 22
user = "postgres"

[projects.production]

[projects.production.servers]

[projects.production.servers.api-01]
address = "10.0.1.5"
port = 22
user = "deploy"
''')
    return config_file


@pytest.fixture
def mock_keyring(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """Mock the keyring module for testing.

    Returns:
        Dictionary storing the mocked credentials.
    """
    credentials: dict[str, str] = {}

    def mock_get_password(service: str, username: str) -> str | None:
        key = f"{service}:{username}"
        return credentials.get(key)

    def mock_set_password(service: str, username: str, password: str) -> None:
        key = f"{service}:{username}"
        credentials[key] = password

    def mock_delete_password(service: str, username: str) -> None:
        key = f"{service}:{username}"
        credentials.pop(key, None)

    monkeypatch.setattr("keyring.get_password", mock_get_password)
    monkeypatch.setattr("keyring.set_password", mock_set_password)
    monkeypatch.setattr("keyring.delete_password", mock_delete_password)

    return credentials


@pytest.fixture
def mock_ssh(monkeypatch: pytest.MonkeyPatch) -> Generator[MagicMock]:
    """Mock the paramiko SSH client for testing.

    Yields:
        Mocked SSHClient instance.
    """
    mock_client = MagicMock()
    mock_transport = MagicMock()
    mock_channel = MagicMock()

    mock_client.get_transport.return_value = mock_transport
    mock_transport.open_session.return_value = mock_channel
    mock_channel.recv_exit_status.return_value = 0

    # Patch at import time for paramiko.SSHClient
    import paramiko


    def mock_ssh_client_factory(*args: Any, **kwargs: Any) -> MagicMock:
        return mock_client

    monkeypatch.setattr(paramiko, "SSHClient", mock_ssh_client_factory)

    yield mock_client

    # Restore is automatic with monkeypatch


@pytest.fixture
def mock_env(monkeypatch: pytest.MonkeyPatch, temp_config_dir: Path) -> dict[str, str]:
    """Set up environment variables for testing.

    Returns:
        Dictionary of environment variables set.
    """
    env_vars = {
        "SWIM_CONFIG": str(temp_config_dir / "config.toml"),
        "HOME": str(temp_config_dir.parent.parent),
    }
    for key, value in env_vars.items():
        monkeypatch.setenv(key, value)
    return env_vars


@pytest.fixture
def capture_output(capsys: pytest.CaptureFixture[str]) -> Generator[pytest.CaptureFixture[str]]:
    """Provide capsys fixture with a more descriptive name.

    Yields:
        The capsys fixture for capturing stdout/stderr.
    """
    yield capsys


@pytest.fixture
def empty_config_file(temp_config_dir: Path) -> Path:
    """Create an empty config file with no servers.

    Returns:
        Path to the temporary config file.
    """
    config_file = temp_config_dir / "config.toml"
    config_file.write_text('''[settings]
default_project = "hosts"

[projects]
''')
    return config_file
