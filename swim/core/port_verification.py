"""SSH-based port verification for swims daemon."""

from __future__ import annotations

from dataclasses import dataclass

from swim.core.ssh import SSHConnection


@dataclass
class PortVerificationResult:
    """Result of port verification."""

    client_port: int
    server_port: int | None
    verified: bool
    error: str | None = None

    @property
    def ports_match(self) -> bool | None:
        """Check if ports match. None if verification failed."""
        if not self.verified or self.server_port is None:
            return None
        return self.client_port == self.server_port


def read_remote_swims_port(
    host: str,
    ssh_port: int,
    user: str,
    password: str | None = None,
    key_path: str | None = None,
) -> int | None:
    """Read swims port from remote server's config."""
    conn = SSHConnection(
        host=host,
        port=ssh_port,
        user=user,
        password=password,
        key_path=key_path,
    )

    try:
        with conn:
            result = conn.execute("cat ~/.config/swim/config.toml 2>/dev/null || echo ''")
            if not result.stdout:
                return 8018  # Default if no config

            import tomllib

            try:
                config_data = tomllib.loads(result.stdout)
                return config_data.get("settings", {}).get("swims", {}).get("port", 8018)
            except Exception:
                return 8018
    except Exception:
        return None


def verify_swims_port(
    host: str,
    ssh_port: int,
    user: str,
    client_port: int,
    password: str | None = None,
    key_path: str | None = None,
) -> PortVerificationResult:
    """Verify swims port matches between client and server."""
    try:
        server_port = read_remote_swims_port(host, ssh_port, user, password, key_path)
        if server_port is None:
            return PortVerificationResult(
                client_port=client_port,
                server_port=None,
                verified=False,
                error="Could not read server config via SSH",
            )

        return PortVerificationResult(
            client_port=client_port,
            server_port=server_port,
            verified=True,
        )
    except Exception as e:
        return PortVerificationResult(
            client_port=client_port,
            server_port=None,
            verified=False,
            error=str(e),
        )
