"""Deploy command for Swim CLI.

Implements `swim deploy` to install/upgrade swims agent on remote servers.
"""

from __future__ import annotations

import subprocess
import tempfile
import time
from pathlib import Path

import click

from swim.core.config import Server, load_config
from swim.core.errors import ExitCode
from swim.core.keyring_manager import get_credential
from swim.core.resolver import resolve_targets
from swim.core.ssh import SSHConnection
from swim.ui import console, error, info, success, warning

# Embedded install script (minimal version for remote execution)
INSTALL_SCRIPT = """#!/bin/bash
set -e

WHEEL_PATH="$1"
SWIMS_DIR="${HOME}/.local/swims"
SWIMS_BIN="${HOME}/.local/bin"

# Install uv if needed
if ! command -v uv &> /dev/null; then
    echo "[INFO] Installing uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="${HOME}/.local/bin:${PATH}"
fi

# Create directories
mkdir -p "${SWIMS_DIR}" "${SWIMS_BIN}"

# Create/recreate venv with Python 3.13
cd "${SWIMS_DIR}"
[ -d ".venv" ] && rm -rf .venv
"${HOME}/.local/bin/uv" venv --python 3.13

# Install swims
"${HOME}/.local/bin/uv" pip install "${WHEEL_PATH}[server]"

# Create user symlink
ln -sf "${SWIMS_DIR}/.venv/bin/swims" "${SWIMS_BIN}/swims"

# Try system-wide symlink
if sudo -n true 2>/dev/null; then
    sudo ln -sf "${SWIMS_BIN}/swims" /usr/local/bin/swims
fi

# Verify
"${SWIMS_BIN}/swims" --version
"""


def _find_wheel() -> Path | None:
    """Find the latest beheswim wheel in dist/ directory."""
    dist_dir = Path(__file__).parent.parent.parent / "dist"
    if not dist_dir.exists():
        return None

    wheels = sorted(dist_dir.glob("beheswim-*.whl"), reverse=True)
    return wheels[0] if wheels else None


def _build_wheel() -> Path | None:
    """Build wheel using uv build."""
    project_root = Path(__file__).parent.parent.parent

    info("Building wheel...")
    result = subprocess.run(
        ["uv", "build"],
        cwd=project_root,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        error(f"Build failed: {result.stderr}")
        return None

    return _find_wheel()


def _deploy_to_server(
    server: Server,
    project_name: str,
    wheel_path: Path,
    start_daemon: bool = True,
) -> bool:
    """Deploy swims to a remote server.

    Args:
        server: Server configuration.
        project_name: Project name for credential lookup.
        wheel_path: Path to wheel file.
        start_daemon: Whether to start the daemon after install.

    Returns:
        True if deployment succeeded.
    """
    # Get credentials
    password = get_credential(project_name, server.alias, server.user)
    if not password:
        error(f"No credentials found for {server.user}@{server.address}")
        return False

    remote_wheel = f"/tmp/{wheel_path.name}"

    with tempfile.NamedTemporaryFile(mode="w", suffix=".sh", delete=False) as f:
        f.write(INSTALL_SCRIPT)
        local_script = f.name

    try:
        with SSHConnection(
            host=server.address,
            port=server.port,
            user=server.user,
            password=password,
            key_path=server.ssh_key,
        ) as conn:
            # Step 1: Upload wheel and install script in a single SFTP session
            info(f"  Uploading {wheel_path.name}...")
            remote_script = "/tmp/install-swims.sh"
            with conn.sftp() as sftp_session:
                sftp_session.put(str(wheel_path), remote_wheel)
                sftp_session.chmod(remote_wheel, 0o644)  # Read-only for owner
                sftp_session.put(local_script, remote_script)
                sftp_session.chmod(remote_script, 0o700)  # Executable only for owner

                # Verify permissions after upload
                wheel_stat = sftp_session.stat(remote_wheel)
                script_stat = sftp_session.stat(remote_script)
                assert wheel_stat.st_mode is not None, "Wheel stat mode is None"
                assert script_stat.st_mode is not None, "Script stat mode is None"
                assert (
                    wheel_stat.st_mode & 0o777 == 0o644
                ), f"Wheel permissions incorrect: {oct(wheel_stat.st_mode)}"
                assert (
                    script_stat.st_mode & 0o777 == 0o700
                ), f"Script permissions incorrect: {oct(script_stat.st_mode)}"

            # Step 2: Run install script

            info("  Running installer...")
            result = conn.execute(f"bash {remote_script} {remote_wheel}")

            if "swims" not in result.stdout:
                error("  Install verification failed")
                if result.stderr:
                    console.print(f"    [red]{result.stderr}[/red]")
                return False

            # Extract version from output
            for line in result.stdout.split("\n"):
                if "swims" in line:
                    console.print(f"    [dim]{line.strip()}[/dim]")
                    break

            # Step 3: Stop existing daemon if running
            info("  Stopping existing daemon...")
            conn.execute(
                "swims stop 2>/dev/null || ~/.local/bin/swims stop 2>/dev/null || true"
            )

            # Step 4: Start daemon if requested
            if start_daemon:
                info("  Starting daemon...")
                # Use nohup and background to avoid blocking SSH session
                conn.execute(
                    "nohup swims start >/dev/null 2>&1 &"
                    " || nohup ~/.local/bin/swims start >/dev/null 2>&1 &"
                )

                # Poll until daemon is running or timeout (up to 10s)
                started = False
                for _ in range(10):
                    time.sleep(1)
                    status_result = conn.execute(
                        "swims status 2>&1 || ~/.local/bin/swims status 2>&1"
                    )
                    if "running" in status_result.stdout.lower():
                        started = True
                        break

                if started:
                    console.print("    [green]Daemon started successfully[/green]")
                else:
                    warning(
                        "  Daemon did not respond within 10s — check logs with: swims status"
                    )

            # Cleanup
            conn.execute(f"rm -f {remote_wheel} {remote_script}")

            return True

    except Exception as e:
        error(f"  Deployment failed: {e}")
        return False
    finally:
        Path(local_script).unlink(missing_ok=True)


@click.command("deploy")
@click.argument("target")
@click.option("--build/--no-build", default=True, help="Build wheel before deploying.")
@click.option("--start/--no-start", default=True, help="Start daemon after install.")
@click.option("--wheel", type=click.Path(exists=True), help="Use specific wheel file.")
def deploy_cmd(target: str, build: bool, start: bool, wheel: str | None) -> None:
    """Deploy swims agent to remote server(s).

    Installs or upgrades the swims agent on remote servers using uv
    for Python version management. Handles Python 3.13 installation
    automatically.

    \\b
    Examples:
      swim deploy web01           Deploy to 'web01' server
      swim deploy production      Deploy to all servers in 'production' project
      swim deploy --no-start db   Deploy without starting daemon
      swim deploy --wheel dist/beheswim-0.3.1-py3-none-any.whl web01
    """
    config = load_config()

    # Find wheel file
    if wheel:
        wheel_path = Path(wheel)
    elif build:
        wheel_path = _build_wheel()
        if not wheel_path:
            error("Failed to build wheel")
            raise click.exceptions.Exit(ExitCode.DEPLOY_FAILED)
    else:
        wheel_path = _find_wheel()
        if not wheel_path:
            error("No wheel found. Run 'uv build' or use --wheel option")
            raise click.exceptions.Exit(ExitCode.DEPLOY_FAILED)

    info(f"Using wheel: {wheel_path.name}")

    # Resolve target to servers
    resolved = resolve_targets(target, config)
    if not resolved:
        error(f"Target not found: {target}")
        raise click.exceptions.Exit(ExitCode.NOT_FOUND)

    servers: list[tuple[str, str, Server]] = [
        (project_name, server.alias, server) for project_name, server in resolved
    ]

    info(f"Deploying to {len(servers)} server(s)...")
    console.print()

    succeeded = 0
    failed = 0

    for project_name, alias, server in servers:
        console.print(f"[bold]{alias}[/bold] ({server.user}@{server.address})")

        if _deploy_to_server(server, project_name, wheel_path, start):
            success("  Deployed successfully")
            succeeded += 1
        else:
            failed += 1

        console.print()

    # Summary
    if failed == 0:
        success(f"Deployed to {succeeded} server(s)")
    else:
        warning(f"Deployed to {succeeded} server(s), {failed} failed")
        raise click.exceptions.Exit(1)
