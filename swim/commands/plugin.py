"""Plugin management commands for Swim CLI.

Implements `swim plugin` subcommands:
  list    — List plugins on a remote server
  install — Upload plugin file(s) and trigger reload
  remove  — Remove plugin from server and trigger reload
  reload  — Trigger plugin hot-reload on a server
  status  — Show plugin health from verbose /health
"""
from __future__ import annotations

import re
from pathlib import Path

import click

from swim.core.config import load_config, resolve_swims_port
from swim.core.resolver import find_server, parse_target
from swim.core.swims_client import SwimsClient, SwimsClientError
from swim.ui import console, error, info, success, swims_error, warning

# A plugin name becomes a remote file name and, for `remove`, part of a shell
# command, so only identifier-like names are accepted.
_PLUGIN_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_-]*")


def _require_safe_name(name: str) -> None:
    if not _PLUGIN_NAME.fullmatch(name):
        error(f"Invalid plugin name: {name!r} (letters, digits, '_' and '-' only)")
        raise click.exceptions.Exit(1)


@click.group("plugin")
def plugin_cmd() -> None:
    """Manage plugins on remote swims servers."""
    pass


@plugin_cmd.command("list")
@click.argument("target")
def plugin_list(target: str) -> None:
    """List plugins installed on TARGET server.

    \b
    Examples:
      swim plugin list strix-halo
      swim plugin list web01@prod
    """
    config = load_config()
    parsed = parse_target(target)
    result = find_server(config, parsed)
    if not result:
        error(f"Server not found: {target}")
        raise click.exceptions.Exit(1)
    _, server = result
    port = resolve_swims_port(server, config)
    client = SwimsClient(host=server.address, port=port)
    try:
        resp = client.list_plugins()
    except SwimsClientError as e:
        swims_error(f"Failed to list plugins on {target}", e)
        raise click.exceptions.Exit(1) from None

    plugins = resp.get("plugins", [])
    if not plugins:
        info(f"No plugins loaded on {target}")
        return

    console.print(f"\n[bold]{target}[/bold] — {len(plugins)} plugin(s)\n")
    for p in plugins:
        name = p.get("name", "?")
        ver  = p.get("version", "?")
        desc = p.get("description", "")
        ncmd = p.get("command_count", 0)
        console.print(f"  [cyan]{name}[/cyan]  v{ver}  {ncmd} cmd(s)  {desc}")
    console.print()


@plugin_cmd.command("install")
@click.argument("file", type=click.Path(exists=True, path_type=Path))
@click.argument("target")
@click.option("--no-reload", is_flag=True, help="Skip automatic plugin reload after install")
def plugin_install(file: Path, target: str, no_reload: bool) -> None:
    """Upload FILE to TARGET server's plugin directory and reload.

    Also uploads FILE.toml manifest sidecar if present.

    \b
    Examples:
      swim plugin install inference.py strix-halo
      swim plugin install my_plugin.py web01@prod
    """
    from swim.core.keyring_manager import get_credential
    from swim.core.ssh import SSHConnection

    config = load_config()
    parsed = parse_target(target)
    result = find_server(config, parsed)
    if not result:
        error(f"Server not found: {target}")
        raise click.exceptions.Exit(1)
    project, server = result

    password = get_credential(project.name, server.alias, server.user)
    if not password:
        error(f"No credentials found for {server.user}@{server.address}")
        raise click.exceptions.Exit(1)

    # Derive remote filename from PLUGIN_META["name"] if present in the source,
    # so that e.g. inference_plugin.py is deployed as inference.py.
    _meta_match = re.search(r'PLUGIN_META\s*=\s*\{[^}]*"name"\s*:\s*"([^"]+)"', file.read_text())
    remote_stem = _meta_match.group(1) if _meta_match else file.stem
    _require_safe_name(remote_stem)
    remote_filename = f"{remote_stem}.py"

    files_to_upload: list[tuple[Path, str]] = [(file, remote_filename)]
    manifest = file.with_suffix(".toml")
    if manifest.exists():
        files_to_upload.append((manifest, f"{remote_stem}.toml"))

    display_names = ", ".join(rn for _, rn in files_to_upload)
    info(f"Uploading {display_names} to {target}...")
    try:
        with SSHConnection(
            host=server.address, port=server.port,
            user=server.user, password=password, key_path=server.ssh_key,
        ) as conn:
            # Ensure plugin dir exists and get its absolute path.
            # SFTP does not expand ~, so we resolve it via the shell first.
            remote_dir = conn.execute("mkdir -p ~/.config/swim/plugins && echo ~/.config/swim/plugins").stdout.strip()
            with conn.sftp() as sftp:
                for f, rn in files_to_upload:
                    remote_path = f"{remote_dir}/{rn}"
                    sftp.put(str(f), remote_path)
                    info(f"  Uploaded {rn}")

            if not no_reload:
                info("  Triggering plugin reload...")
                port = resolve_swims_port(server, config)
                client = SwimsClient(host=server.address, port=port)
                try:
                    resp = client.reload_plugins()
                    loaded = resp.get("loaded_count", 0)
                    failed = resp.get("failed_count", 0)
                    if failed:
                        warning(f"  Reload: {loaded} loaded, {failed} failed")
                    else:
                        success(f"  Reload: {loaded} plugin(s) loaded")
                except SwimsClientError:
                    # Fallback: SIGHUP via SSH
                    conn.execute("kill -HUP $(cat /tmp/swims.pid) 2>/dev/null || true")
                    info("  Sent SIGHUP to daemon")

    except Exception as e:
        error(f"Install failed: {e}")
        raise click.exceptions.Exit(1) from None

    success(f"Plugin {remote_filename} installed on {target}")


@plugin_cmd.command("remove")
@click.argument("name")
@click.argument("target")
@click.option("-f", "--force", is_flag=True, help="Skip confirmation prompt")
def plugin_remove(name: str, target: str, force: bool) -> None:
    """Remove plugin NAME from TARGET server and reload.

    \b
    Examples:
      swim plugin remove inference strix-halo
    """
    _require_safe_name(name)

    from swim.core.keyring_manager import get_credential
    from swim.core.ssh import SSHConnection

    config = load_config()
    parsed = parse_target(target)
    result = find_server(config, parsed)
    if not result:
        error(f"Server not found: {target}")
        raise click.exceptions.Exit(1)
    project, server = result

    if not force:
        # Simple click confirmation
        click.confirm(f"Remove plugin '{name}' from {target}?", abort=True)

    password = get_credential(project.name, server.alias, server.user)
    if not password:
        error(f"No credentials found for {server.user}@{server.address}")
        raise click.exceptions.Exit(1)

    remote_dir = "~/.config/swim/plugins"
    try:
        with SSHConnection(
            host=server.address, port=server.port,
            user=server.user, password=password, key_path=server.ssh_key,
        ) as conn:
            conn.execute(f"rm -f {remote_dir}/{name}.py {remote_dir}/{name}.toml")
            conn.execute("kill -HUP $(cat /tmp/swims.pid) 2>/dev/null || true")
    except Exception as e:
        error(f"Remove failed: {e}")
        raise click.exceptions.Exit(1) from None

    success(f"Plugin '{name}' removed from {target}")


@plugin_cmd.command("reload")
@click.argument("target")
def plugin_reload(target: str) -> None:
    """Trigger plugin hot-reload on TARGET server.

    \b
    Examples:
      swim plugin reload strix-halo
    """
    config = load_config()
    parsed = parse_target(target)
    result = find_server(config, parsed)
    if not result:
        error(f"Server not found: {target}")
        raise click.exceptions.Exit(1)
    _, server = result
    port = resolve_swims_port(server, config)
    client = SwimsClient(host=server.address, port=port)
    try:
        resp = client.reload_plugins()
        loaded = resp.get("loaded_count", 0)
        failed = resp.get("failed_count", 0)
        errors_list = resp.get("errors", [])
        if failed:
            warning(f"Reload: {loaded} loaded, {failed} failed")
            for err in errors_list:
                error(f"  {err}")
        else:
            success(f"Reload: {loaded} plugin(s) loaded")
    except SwimsClientError as e:
        swims_error(f"Failed to reload plugins on {target}", e)
        raise click.exceptions.Exit(1) from None


@plugin_cmd.command("status")
@click.argument("target")
def plugin_status(target: str) -> None:
    """Show plugin health on TARGET server (verbose).

    \b
    Examples:
      swim plugin status strix-halo
    """
    config = load_config()
    parsed = parse_target(target)
    result = find_server(config, parsed)
    if not result:
        error(f"Server not found: {target}")
        raise click.exceptions.Exit(1)
    _, server = result
    port = resolve_swims_port(server, config)
    client = SwimsClient(host=server.address, port=port)
    try:
        health = client.get_health(verbose=True)
    except SwimsClientError as e:
        swims_error(f"Failed to get health from {target}", e)
        raise click.exceptions.Exit(1) from None

    overall = health.get("status", "unknown")
    console.print(f"\n[bold]{target}[/bold] — overall: [bold]{overall}[/bold]\n")
    for plugin in health.get("plugins", []):
        name   = plugin.get("name", "?")
        status = plugin.get("status", "?")
        msg    = plugin.get("message", "")
        color  = {"healthy": "green", "degraded": "yellow", "unhealthy": "red"}.get(status, "dim")
        console.print(f"  [{color}]●[/{color}] [cyan]{name}[/cyan]  {msg}")
    console.print()
