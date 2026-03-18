"""Keyring management for Swim credentials.

Provides secure credential storage using the system keyring.
Uses composite key format: project:alias:user per data-model.md.
"""

from __future__ import annotations

import contextlib
import json
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

import keyring

if TYPE_CHECKING:
    from keyring import errors

# Keyring service name for all Swim credentials
SERVICE_NAME = "swim"

# Sudo password expiry (24 hours)
SUDO_PASSWORD_EXPIRY_HOURS = 24


def make_composite_key(project: str, alias: str, user: str) -> str:
    """Create a composite key for keyring storage.

    Args:
        project: The project name.
        alias: The server alias.
        user: The username.

    Returns:
        Composite key in format: project:alias:user
    """
    return f"{project}:{alias}:{user}"


def get_credential(project: str, alias: str, user: str) -> str | None:
    """Retrieve SSH password from keyring.

    Args:
        project: The project name.
        alias: The server alias.
        user: The username.

    Returns:
        The stored password, or None if not found.
    """
    composite_key = make_composite_key(project, alias, user)
    return keyring.get_password(SERVICE_NAME, composite_key)


def set_credential(project: str, alias: str, user: str, password: str) -> None:
    """Store SSH password in keyring.

    Args:
        project: The project name.
        alias: The server alias.
        user: The username.
        password: The password to store.
    """
    composite_key = make_composite_key(project, alias, user)
    keyring.set_password(SERVICE_NAME, composite_key, password)


def delete_credential(project: str, alias: str, user: str) -> None:
    """Delete SSH password from keyring.

    Args:
        project: The project name.
        alias: The server alias.
        user: The username.
    """
    composite_key = make_composite_key(project, alias, user)
    with contextlib.suppress(Exception):  # keyring.errors.PasswordDeleteError
        keyring.delete_password(SERVICE_NAME, composite_key)


def get_sudo_credential(project: str, alias: str, user: str) -> str | None:
    """Retrieve sudo password from keyring if not expired.

    Args:
        project: The project name.
        alias: The server alias.
        user: The username.

    Returns:
        The stored sudo password if not expired, or None if not found or expired.
    """
    composite_key = f"{make_composite_key(project, alias, user)}:sudo"
    data_str = keyring.get_password(SERVICE_NAME, composite_key)

    if not data_str:
        return None

    try:
        data = json.loads(data_str)
        saved_at = datetime.fromisoformat(data["saved_at"])

        if datetime.now() - saved_at > timedelta(hours=SUDO_PASSWORD_EXPIRY_HOURS):
            return None

        return data["password"]
    except (json.JSONDecodeError, KeyError, ValueError):
        return None


def set_sudo_credential(project: str, alias: str, user: str, password: str) -> None:
    """Store sudo password in keyring with timestamp.

    Args:
        project: The project name.
        alias: The server alias.
        user: The username.
        password: The sudo password to store.
    """
    composite_key = f"{make_composite_key(project, alias, user)}:sudo"
    data = {
        "password": password,
        "saved_at": datetime.now().isoformat(),
    }
    keyring.set_password(SERVICE_NAME, composite_key, json.dumps(data))


def delete_sudo_credential(project: str, alias: str, user: str) -> None:
    """Delete sudo password from keyring.

    Args:
        project: The project name.
        alias: The server alias.
        user: The username.
    """
    composite_key = f"{make_composite_key(project, alias, user)}:sudo"
    with contextlib.suppress(Exception):  # keyring.errors.PasswordDeleteError
        keyring.delete_password(SERVICE_NAME, composite_key)


def delete_all_credentials(project: str, alias: str, user: str) -> None:
    """Delete both SSH and sudo credentials from keyring.

    Args:
        project: The project name.
        alias: The server alias.
        user: The username.
    """
    delete_credential(project, alias, user)
    delete_sudo_credential(project, alias, user)
