"""Core modules for Swim - business logic and utilities."""

from swim.core.config import (
    Config,
    Project,
    Server,
    get_config_path,
    load_config,
    save_config,
)
from swim.core.keyring_manager import (
    delete_all_credentials,
    delete_credential,
    delete_sudo_credential,
    get_credential,
    get_sudo_credential,
    make_composite_key,
    set_credential,
    set_sudo_credential,
)
from swim.core.resolver import (
    ParsedTarget,
    find_server,
    find_servers_by_alias,
    parse_target,
)

__all__ = [
    # Config
    "Config",
    "Project",
    "Server",
    "get_config_path",
    "load_config",
    "save_config",
    # Keyring
    "delete_all_credentials",
    "delete_credential",
    "delete_sudo_credential",
    "get_credential",
    "get_sudo_credential",
    "make_composite_key",
    "set_credential",
    "set_sudo_credential",
    # Resolver
    "ParsedTarget",
    "find_server",
    "find_servers_by_alias",
    "parse_target",
]
