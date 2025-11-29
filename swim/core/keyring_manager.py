"""Keyring management for Swim credentials.

Provides secure credential storage using the system keyring.
Uses composite key format: project:alias:user per data-model.md.
"""

from __future__ import annotations

import contextlib

import keyring

# Keyring service name for all Swim credentials
SERVICE_NAME = "swim"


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
    with contextlib.suppress(keyring.errors.PasswordDeleteError):
        keyring.delete_password(SERVICE_NAME, composite_key)


def get_sudo_credential(project: str, alias: str, user: str) -> str | None:
    """Retrieve sudo password from keyring.

    Args:
        project: The project name.
        alias: The server alias.
        user: The username.

    Returns:
        The stored sudo password, or None if not found.
    """
    composite_key = f"{make_composite_key(project, alias, user)}:sudo"
    return keyring.get_password(SERVICE_NAME, composite_key)


def set_sudo_credential(project: str, alias: str, user: str, password: str) -> None:
    """Store sudo password in keyring.

    Args:
        project: The project name.
        alias: The server alias.
        user: The username.
        password: The sudo password to store.
    """
    composite_key = f"{make_composite_key(project, alias, user)}:sudo"
    keyring.set_password(SERVICE_NAME, composite_key, password)


def delete_sudo_credential(project: str, alias: str, user: str) -> None:
    """Delete sudo password from keyring.

    Args:
        project: The project name.
        alias: The server alias.
        user: The username.
    """
    composite_key = f"{make_composite_key(project, alias, user)}:sudo"
    with contextlib.suppress(keyring.errors.PasswordDeleteError):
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
